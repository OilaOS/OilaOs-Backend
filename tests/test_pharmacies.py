import io
from datetime import timedelta

import pytest
from conftest import client_for
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.utils import timezone
from openpyxl import Workbook

from accounts.models import User
from catalog.models import Product
from catalog.text import normalize, search_key
from pharmacies.models import Offer, Organization, PriceImport

API = "/api/v1"


def make_product(name="Paratsetamol", strength="500 mg", **extra):
    extra.setdefault("form", "tabletka")
    extra.setdefault("pack_size", 10)
    return Product.objects.create(name=name, strength=strength, **extra)


def csv_file(*lines, name="price.csv", encoding="utf-8"):
    return SimpleUploadedFile(name, "\n".join(lines).encode(encoding))


@pytest.fixture
def make_pharmacy(db):
    counter = iter(range(1, 100))

    def make(approved=True):
        number = next(counter)
        client = client_for(User.objects.create_user(phone=f"+99891{number:07d}"))
        response = client.post(
            f"{API}/pharmacy/organizations",
            {
                "name": f"Dorixona {number}",
                "tin": f"{number:09d}",
                "license_number": "L-1",
                "license_expires": str(timezone.localdate() + timedelta(days=100)),
            },
        )
        assert response.status_code == 201, response.data
        organization = Organization.objects.get(pk=response.data["organization"]["id"])
        if approved:
            organization.status = Organization.Status.APPROVED
            organization.save()
        branch = client.post(
            f"{API}/pharmacy/branches",
            {
                "name": "Markaz",
                "address": "Toshkent",
                "latitude": 41.31,
                "longitude": 69.28,
                "phone": "+998901234567",
            },
        ).data
        return client, organization, branch["id"]

    return make


def upload(client, branch_id, file, **extra):
    return client.post(
        f"{API}/pharmacy/imports",
        {"branch_id": branch_id, "file": file, **extra},
        format="multipart",
    )


def apply(client, import_id, **data):
    return client.post(f"{API}/pharmacy/imports/{import_id}/apply", data, format="json")


def public(client, product, **params):
    return client.get(f"{API}/catalog/products/{product.pk}/offers", params).data["results"]


def test_normalize_keeps_strengths_apart():
    assert normalize("Парацетамол 500МГ №10") == normalize("парацетамол  500 мг № 10")
    assert normalize("Бисопролол 2,5мг") == normalize("бисопролол 2.5 мг")
    assert normalize("Amlodipin 5 mg") != normalize("Amlodipin 50 mg")
    assert normalize("Amlodipin 2.5 mg") != normalize("Amlodipin 25 mg")


@pytest.mark.parametrize(
    "spellings",
    [
        ("Парацетамол", "paratsetamol", "Paracetamol"),
        ("Амоксициллин", "amoksitsillin", "Amoxicillin"),
        ("Цитрамон", "sitramon", "Citramon"),
        ("Кальций", "kalsiy"),
        ("Витамин С", "vitamin C"),
        ("Йод", "yod"),
        ("Но-шпа 40мг", "no-shpa 40 mg"),
    ],
)
def test_search_key_joins_scripts(spellings):
    assert len({search_key(s) for s in spellings}) == 1, [search_key(s) for s in spellings]


def test_search_key_keeps_numbers():
    assert search_key("500 мг №100") == "500 mg №100"


@pytest.mark.parametrize("query", ["paratsetamol", "Paracetamol", "ПАРАЦЕТ", "paracetamol 500mg"])
def test_search_finds_cyrillic_product_in_any_script(make_pharmacy, query):
    product = make_product("Парацетамол", "500 мг")
    client, _, _ = make_pharmacy()
    found = client.get(f"{API}/catalog/products", {"q": query}).data["results"]
    assert [p["id"] for p in found] == [product.pk]


def test_import_then_user_finds_price(make_pharmacy):
    product = make_product(barcode="4780000000001", max_price=4000)
    client, _, branch = make_pharmacy()
    response = upload(
        client,
        branch,
        csv_file("Nomi;Narxi;Qoldiq", "Paratsetamol 500mg tabletka №10;4 500;3"),
    )
    assert response.status_code == 201, response.data
    assert response.data["summary"]["matched"] == 1
    assert not Offer.objects.exists()  # checking a file changes nothing

    assert apply(client, response.data["id"]).status_code == 200
    assert apply(client, response.data["id"]).data["error"]["code"] == "import_already_applied"

    offers = public(client, product, lat=41.3, lng=69.3)
    assert offers[0]["price"] == 4500
    assert offers[0]["above_max_price"] is True
    assert offers[0]["distance_km"] > 0
    assert "quantity" not in offers[0]

    found = client.get(f"{API}/catalog/products", {"q": "paratsetamol 500"}).data["results"]
    assert [p["id"] for p in found] == [product.pk]


def test_xlsx_with_barcodes_and_russian_csv(make_pharmacy):
    product = make_product("Парацетамол", "500 мг", form="таб", barcode="4780000000001")
    client, _, branch = make_pharmacy()
    book = Workbook()
    book.active.append(["Штрихкод", "Цена"])
    book.active.append([4780000000001.0, 3200])
    buffer = io.BytesIO()
    book.save(buffer)
    response = upload(client, branch, SimpleUploadedFile("p.xlsx", buffer.getvalue()))
    assert response.data["summary"]["matched"] == 1, response.data

    russian = csv_file("Наименование;Цена", "Парацетамол 500мг таб №10;3300", encoding="cp1251")
    response = upload(client, branch, russian)
    assert response.data["summary"]["matched"] == 1, response.data
    apply(client, response.data["id"])
    assert Offer.objects.get(product=product).price == 3300


def test_unmatched_row_is_suggested_then_remembered(make_pharmacy):
    five = make_product("Amlodipin", "5 mg")
    make_product("Amlodipin", "50 mg")
    client, _, branch = make_pharmacy()
    lines = ("name,price", "Amlodipin tab 5mg,9000")
    first = upload(client, branch, csv_file(*lines)).data
    assert first["summary"]["unmatched"] == 1

    row = client.get(f"{API}/pharmacy/imports/{first['id']}/rows").data["results"][0]
    assert five.pk in [s["id"] for s in row["suggestions"]]
    matched = client.post(
        f"{API}/pharmacy/imports/{first['id']}/rows/{row['id']}/match", {"product_id": five.pk}
    )
    assert matched.data["status"] == "matched", matched.data

    second = upload(client, branch, csv_file(*lines)).data
    assert second["summary"]["matched"] == 1
    # The alias belongs to this pharmacy only.
    other_client, _, other_branch = make_pharmacy()
    assert upload(other_client, other_branch, csv_file(*lines)).data["summary"]["unmatched"] == 1


def test_two_makers_of_one_label_are_not_guessed(make_pharmacy):
    make_product(manufacturer="A")
    make_product(manufacturer="B")
    client, _, branch = make_pharmacy()
    file = csv_file("name,price", "Paratsetamol 500 mg tabletka №10,100")
    assert upload(client, branch, file).data["summary"]["unmatched"] == 1


def test_bad_and_repeated_rows_are_reported(make_pharmacy):
    make_product(barcode="1")
    client, _, branch = make_pharmacy()
    file = csv_file("barcode,price,quantity", "1,100,2", "1,200,2", "2,abc,1", "3,100,-1")
    summary = upload(client, branch, file).data["summary"]
    assert (summary["matched"], summary["error"]) == (1, 3)

    file.seek(0)
    created = upload(client, branch, file).data
    rows = f"{API}/pharmacy/imports/{created['id']}/rows"
    broken = client.get(rows, {"status": "error"}).data["results"][-1]
    response = client.post(f"{rows}/{broken['id']}/match", {"product_id": Product.objects.get().pk})
    assert response.data["error"]["code"] == "row_has_errors"


@pytest.mark.parametrize(
    ("name", "content", "code"),
    [
        ("p.pdf", b"name,price", "unsupported_file"),
        ("p.csv", b"name,price", "empty_file"),
        ("p.csv", b"a,b\n1,2", "columns_unmapped"),
        ("p.xlsx", b"not a zip", "unreadable_file"),
    ],
)
def test_refused_files(make_pharmacy, name, content, code):
    client, _, branch = make_pharmacy()
    response = upload(client, branch, SimpleUploadedFile(name, content))
    assert response.status_code == 400
    assert response.data["error"]["code"] == code


def test_custom_mapping_is_saved(make_pharmacy):
    make_product(barcode="1")
    client, _, branch = make_pharmacy()
    mapping = '{"barcode": "EAN", "price": "Sum"}'
    response = upload(client, branch, csv_file("EAN,Sum", "1,100"), mapping=mapping)
    assert response.data["summary"]["matched"] == 1, response.data
    again = upload(client, branch, csv_file("EAN,Sum", "1,100"))
    assert again.data["summary"]["matched"] == 1


def test_mass_removal_needs_confirmation_and_old_preview_is_refused(make_pharmacy):
    for number in "123":
        make_product(f"Dori {number}", barcode=number)
    client, _, branch = make_pharmacy()
    full = upload(client, branch, csv_file("barcode,price", "1,10", "2,10", "3,10")).data
    apply(client, full["id"])

    old = upload(client, branch, csv_file("barcode,price", "1,11", "2,11", "3,11")).data
    short = upload(client, branch, csv_file("barcode,price", "1,12")).data
    refused = apply(client, short["id"])
    assert refused.data["error"]["code"] == "too_many_removals"
    assert Offer.objects.filter(in_stock=True).count() == 3

    assert apply(client, short["id"], confirm_removals=True).status_code == 200
    assert Offer.objects.filter(in_stock=True).count() == 1
    assert Offer.objects.count() == 3  # reimport updates rows, never duplicates them
    assert apply(client, old["id"]).data["error"]["code"] == "import_outdated"


def test_only_approved_licensed_and_fresh_offers_are_public(make_pharmacy):
    product = make_product()
    client, organization, branch = make_pharmacy(approved=False)
    client.post(
        f"{API}/pharmacy/offers", {"branch_id": branch, "product_id": product.pk, "price": 5}
    )
    assert public(client, product) == []

    organization.status = Organization.Status.APPROVED
    organization.save()
    assert len(public(client, product)) == 1

    organization.license_expires = timezone.localdate() - timedelta(days=1)
    organization.save()
    assert public(client, product) == []
    organization.license_expires = timezone.localdate()
    organization.save()

    Offer.objects.update(confirmed_at=timezone.now() - timedelta(days=4))
    assert public(client, product)[0]["is_stale"] is True
    Offer.objects.update(confirmed_at=timezone.now() - timedelta(days=8))
    assert public(client, product) == []


def test_fresh_offers_rank_above_cheaper_stale_ones(make_pharmacy):
    product = make_product()
    fresh_client, _, fresh_branch = make_pharmacy()
    stale_client, _, stale_branch = make_pharmacy()
    for client, branch, price in ((fresh_client, fresh_branch, 9), (stale_client, stale_branch, 5)):
        client.post(
            f"{API}/pharmacy/offers",
            {"branch_id": branch, "product_id": product.pk, "price": price},
        )
    Offer.objects.filter(branch_id=stale_branch).update(
        confirmed_at=timezone.now() - timedelta(days=4)
    )
    assert [o["price"] for o in public(fresh_client, product)] == [9, 5]


def test_other_pharmacy_cannot_touch_anything(make_pharmacy, make_family):
    product = make_product(barcode="1")
    client, _, branch = make_pharmacy()
    created = upload(client, branch, csv_file("barcode,price", "1,10")).data
    apply(client, created["id"])
    offer = Offer.objects.get()
    intruder, _, _ = make_pharmacy()

    base = f"{API}/pharmacy"
    assert intruder.get(f"{base}/imports/{created['id']}").status_code == 404
    assert intruder.get(f"{base}/imports/{created['id']}/rows").status_code == 404
    assert apply(intruder, created["id"]).status_code == 404
    assert intruder.patch(f"{base}/offers/{offer.pk}", {"price": 1}).status_code == 404
    assert intruder.get(f"{base}/branches/{branch}").status_code == 404
    assert intruder.get(f"{base}/offers").data["results"] == []
    response = upload(intruder, branch, csv_file("barcode,price", "1,1"))
    assert response.data["error"]["code"] == "branch_not_found"
    response = intruder.post(
        f"{base}/offers", {"branch_id": branch, "product_id": product.pk, "price": 1}
    )
    assert response.data["error"]["code"] == "branch_not_found"

    family_admin = make_family()["admin"][1]
    assert family_admin.get(f"{base}/me").data["error"]["code"] == "no_organization"


def test_staff_roles_blocking_and_review(make_pharmacy):
    client, organization, branch = make_pharmacy()
    base = f"{API}/pharmacy"
    created = client.post(f"{base}/staff", {"phone": "+998931112233"})
    assert created.status_code == 201, created.data
    pharmacist = client_for(User.objects.get(phone="+998931112233"))
    assert pharmacist.get(f"{base}/staff").status_code == 403
    assert pharmacist.patch(f"{base}/me", {"name": "X"}).status_code == 403
    assert pharmacist.get(f"{base}/offers").status_code == 200

    owner_id = client.get(f"{base}/staff").data["results"][0]["id"]
    assert client.delete(f"{base}/staff/{owner_id}").data["error"]["code"] == "last_owner"

    changed = client.patch(f"{base}/me", {"license_number": "L-2"})
    assert changed.data["organization"]["status"] == "pending"
    ignored = client.patch(f"{base}/me", {"status": "approved"})
    assert ignored.data["organization"]["status"] == "pending"

    client.post(f"{base}/staff", {"phone": "+998934445566"})
    leaver = client_for(User.objects.get(phone="+998934445566"))
    own_id = leaver.get(f"{base}/me").data["staff_id"]
    assert leaver.delete(f"{base}/staff/{own_id}").status_code == 204

    organization.refresh_from_db()
    organization.status = Organization.Status.BLOCKED
    organization.save()
    response = upload(pharmacist, branch, csv_file("barcode,price", "1,1"))
    assert response.data["error"]["code"] == "organization_blocked"
    assert not PriceImport.objects.exists()


def test_quantity_zero_means_out_of_stock(make_pharmacy):
    product = make_product()
    client, _, branch = make_pharmacy()
    offer = client.post(
        f"{API}/pharmacy/offers",
        {"branch_id": branch, "product_id": product.pk, "price": 10, "quantity": 0},
    ).data
    assert offer["in_stock"] is False
    patched = client.patch(f"{API}/pharmacy/offers/{offer['id']}", {"quantity": 4}, format="json")
    assert patched.data["in_stock"] is True


def test_catalog_import_is_repeatable(db, tmp_path):
    path = tmp_path / "catalog.csv"
    path.write_text(
        "name,strength,form,pack_size,barcode,max_price\n"
        "Paratsetamol,500 mg,tabletka,10,4780000000001,5000\n"
        "Amlodipin,5 mg,tabletka,30,,\n",
        encoding="utf-8",
    )
    call_command("import_products", str(path))
    call_command("import_products", str(path))
    assert Product.objects.count() == 2


def test_pharmacy_responses_carry_no_family_data(make_pharmacy, make_family):
    member, family_client = make_family()["admin"]
    member.name = "Maxfiy-azo"
    member.save()
    added = family_client.post(
        f"{API}/medications",
        {"member_id": member.pk, "name": "Maxfiy-dori", "times": ["09:00"]},
        format="json",
    )
    assert added.status_code == 201, added.data

    make_product(barcode="1")
    client, _, branch = make_pharmacy()
    created = upload(client, branch, csv_file("barcode,price", "1,10")).data
    apply(client, created["id"])

    base = f"{API}/pharmacy"
    paths = ["me", "branches", "staff", "offers", "imports", f"imports/{created['id']}/rows"]
    for path in paths:
        response = client.get(f"{base}/{path}")
        assert response.status_code == 200, path
        body = response.content.decode()
        assert "Maxfiy" not in body and member.user.phone not in body, path
