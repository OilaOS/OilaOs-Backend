import math
import secrets
from collections import defaultdict
from datetime import timedelta
from difflib import SequenceMatcher

from django.db import IntegrityError, transaction
from django.db.models import Count
from django.utils import timezone

from accounts.models import User
from catalog.models import Product, ProductAlias
from catalog.text import normalize, search_key
from core.errors import APIError
from reservations.trust import LOW_TRUST, branch_trust, disputed_offers

from .auth import hash_key
from .files import column_indexes, parse_price, parse_quantity, read_table
from .models import ApiKey, ImportRow, Offer, Organization, PriceImport, Staff

STALE_AFTER = timedelta(hours=72)  # shown, but ranked below fresh offers
HIDE_AFTER = timedelta(days=7)

# Changing any of these sends an approved pharmacy back to moderation.
REVIEWED_FIELDS = ("name", "tin", "license_number", "license_expires")


# --- organization and staff -------------------------------------------------


@transaction.atomic
def register_organization(user, **fields):
    if Staff.objects.filter(user=user).exists():
        raise APIError("already_staff", "Siz allaqachon dorixona xodimisiz.", 409)
    try:
        with transaction.atomic():
            organization = Organization.objects.create(**fields)
    except IntegrityError as exc:
        raise APIError("tin_taken", "Bu STIR bilan dorixona ro'yxatdan o'tgan.", 409) from exc
    return Staff.objects.create(user=user, organization=organization, role=Staff.Role.OWNER)


def update_organization(organization, changes):
    changed = [f for f, value in changes.items() if getattr(organization, f) != value]
    for field in changed:
        setattr(organization, field, changes[field])
    needs_review = set(changed) & set(REVIEWED_FIELDS)
    if needs_review and organization.status == Organization.Status.APPROVED:
        organization.status = Organization.Status.PENDING
    try:
        with transaction.atomic():
            organization.save()
    except IntegrityError as exc:
        raise APIError("tin_taken", "Bu STIR bilan dorixona ro'yxatdan o'tgan.", 409) from exc
    return organization


@transaction.atomic
def add_staff(organization, phone, role):
    user = User.objects.filter(phone=phone).first() or User.objects.create_user(phone=phone)
    if Staff.objects.filter(user=user).exists():
        raise APIError("already_staff", "Bu raqam allaqachon dorixona xodimi.", 409)
    return Staff.objects.create(user=user, organization=organization, role=role)


@transaction.atomic
def remove_staff(staff):
    owners = Staff.objects.select_for_update().filter(
        organization=staff.organization_id, role=Staff.Role.OWNER
    )
    if staff.role == Staff.Role.OWNER and [o.pk for o in owners] == [staff.pk]:
        raise APIError("last_owner", "Kamida bitta egasi qolishi kerak.", 409)
    staff.delete()


MAX_API_KEYS = 5


def create_api_key(organization, user, name):
    active = ApiKey.objects.filter(organization=organization, revoked_at__isnull=True)
    if active.count() >= MAX_API_KEYS:
        raise APIError("too_many_api_keys", "Avval eski kalitlardan birini o'chiring.", 409)
    key = f"oila_{secrets.token_urlsafe(32)}"
    created = ApiKey.objects.create(
        organization=organization,
        created_by=user,
        name=name,
        prefix=key[:12],
        key_hash=hash_key(key),
    )
    created.key = key  # returned once, never stored
    return created


# --- price list import ------------------------------------------------------


def _find_products(organization, rows):
    """Set product and status on parsed rows: barcode, then our code, then exact name."""
    barcodes = {r.barcode for r in rows if r.barcode}
    codes = {r.code for r in rows if r.code}
    names = {normalize(r.name) for r in rows if r.name}
    values = barcodes | codes | names

    aliases = {}  # (kind, value) -> product; the organization's own alias wins
    for alias in ProductAlias.objects.filter(value__in=values, product__is_active=True).filter(
        organization__isnull=True
    ):
        aliases[alias.kind, alias.value] = alias.product_id
    for alias in ProductAlias.objects.filter(
        value__in=values, product__is_active=True, organization=organization
    ):
        aliases[alias.kind, alias.value] = alias.product_id

    active = Product.objects.filter(is_active=True)
    by_barcode = dict(active.filter(barcode__in=barcodes).values_list("barcode", "id"))
    by_name = defaultdict(list)
    for key, pk in active.filter(match_key__in=names).values_list("match_key", "id"):
        by_name[key].append(pk)

    for row in rows:
        if row.status == ImportRow.Status.ERROR:
            continue
        name = normalize(row.name)
        unique = by_name.get(name, [])
        row.product_id = (
            by_barcode.get(row.barcode)
            or aliases.get((ProductAlias.Kind.BARCODE, row.barcode))
            or aliases.get((ProductAlias.Kind.CODE, row.code))
            or aliases.get((ProductAlias.Kind.NAME, name))
            or (unique[0] if len(unique) == 1 else None)  # two makers: a person decides
        )
        row.status = ImportRow.Status.MATCHED if row.product_id else ImportRow.Status.UNMATCHED


def _parse_row(number, cells, indexes):
    def get(field):
        index = indexes.get(field)
        return cells[index] if index is not None and index < len(cells) else ""

    row = ImportRow(
        number=number,
        name=get("name")[:500],
        barcode=get("barcode")[:32],
        code=get("code")[:64],
        price=parse_price(get("price")),
        status=ImportRow.Status.UNMATCHED,
    )
    errors = []
    if not (row.name or row.barcode or row.code):
        errors.append("nom, shtrix-kod yoki kod yo'q")
    if row.price is None:
        errors.append("narx noto'g'ri")
    if quantity := get("quantity"):
        row.quantity = parse_quantity(quantity)
        if row.quantity is None:
            errors.append("qoldiq noto'g'ri")
    if errors:
        row.status, row.error = ImportRow.Status.ERROR, ", ".join(errors)
    return row


def _reject_duplicates(rows):
    seen = {}
    for row in rows:
        if row.status != ImportRow.Status.MATCHED:
            continue
        if row.product_id in seen:
            row.status = ImportRow.Status.ERROR
            row.error = f"{seen[row.product_id]}-qatordagi dori takrorlangan"
            row.product_id = None
        else:
            seen[row.product_id] = row.number


def _columns(headers, explicit, saved):
    """A mapping sent with the file is binding; a remembered one is only a first guess."""
    if explicit:
        return column_indexes(headers, explicit)
    if saved:
        try:
            return column_indexes(headers, saved)
        except APIError:
            pass  # the file has other headers now: detect them again
    return column_indexes(headers, {})


def _store_import(branch, user, rows, **fields):
    _find_products(branch.organization, rows)
    _reject_duplicates(rows)
    price_import = PriceImport.objects.create(branch=branch, created_by=user, **fields)
    for row in rows:
        row.price_import = price_import
    ImportRow.objects.bulk_create(rows, batch_size=1000)
    return price_import


API_FIELDS = ("name", "barcode", "code", "price", "quantity")


@transaction.atomic
def sync_prices(branch, user, items, full=False, confirm_removals=False):
    """Prices sent by the pharmacy's own system: checked and applied in one request."""
    indexes = {field: i for i, field in enumerate(API_FIELDS)}
    rows = []
    for number, item in enumerate(items, start=1):
        cells = ["" if item.get(f) is None else str(item[f]).strip() for f in API_FIELDS]
        rows.append(_parse_row(number, cells, indexes))

    price_import = _store_import(branch, user, rows, filename="API", source=PriceImport.Source.API)
    if any(row.status == ImportRow.Status.MATCHED for row in rows):
        return apply_import(price_import, confirm_removals, full=full)
    # Nothing to change. It is still closed, so nobody can apply it as a full list later.
    price_import.status = PriceImport.Status.APPLIED
    price_import.applied_at = timezone.now()
    price_import.save(update_fields=["status", "applied_at"])
    return price_import


@transaction.atomic
def create_import(branch, user, upload, mapping):
    organization = branch.organization
    headers, table = read_table(upload)
    indexes = _columns(headers, mapping, organization.column_mapping)

    rows = [_parse_row(number, cells, indexes) for number, cells in table]
    price_import = _store_import(branch, user, rows, filename=upload.name[-255:])

    organization.column_mapping = {field: headers[i] for field, i in indexes.items()}
    organization.save(update_fields=["column_mapping"])
    return price_import


def _disappearing_offers(price_import):
    """In-stock offers of the branch that the file does not mention."""
    listed = price_import.rows.filter(product__isnull=False).values("product_id")
    return Offer.objects.filter(branch=price_import.branch_id, in_stock=True).exclude(
        product_id__in=listed
    )


def import_summary(price_import):
    counts = dict.fromkeys(ImportRow.Status.values, 0)
    grouped = price_import.rows.order_by().values_list("status").annotate(Count("id"))
    counts.update(dict(grouped))
    summary = {"total": sum(counts.values()), **counts}
    summary["will_be_out_of_stock"] = (
        _disappearing_offers(price_import).count()
        if price_import.status == PriceImport.Status.PREVIEW
        else 0
    )
    return summary


def _lock_preview(price_import):
    locked = PriceImport.objects.select_for_update().get(pk=price_import.pk)
    if locked.status != PriceImport.Status.PREVIEW:
        raise APIError("import_already_applied", "Bu import allaqachon qo'llangan.", 409)
    return locked


@transaction.atomic
def apply_import(price_import, confirm_removals=False, full=True):
    price_import = _lock_preview(price_import)
    newer = PriceImport.objects.filter(
        branch=price_import.branch_id,
        status=PriceImport.Status.APPLIED,
        pk__gt=price_import.pk,
    )
    if newer.exists():
        raise APIError("import_outdated", "Bundan yangiroq fayl allaqachon qo'llangan.", 409)

    rows = list(price_import.rows.filter(status=ImportRow.Status.MATCHED, product__isnull=False))
    if not rows:
        raise APIError("nothing_to_apply", "Moslangan qator yo'q.")

    # A partial update says nothing about the products it leaves out.
    removed = _disappearing_offers(price_import) if full else Offer.objects.none()
    removed_count = removed.count()
    in_stock = Offer.objects.filter(branch=price_import.branch_id, in_stock=True).count()
    if removed_count * 2 > in_stock and not confirm_removals:
        raise APIError(
            "too_many_removals",
            "Fayl qo'llansa, mavjud dorilarning yarmidan ko'pi 'yo'q' bo'ladi.",
            409,
            details={"will_be_out_of_stock": removed_count, "in_stock": in_stock},
        )
    removed.update(in_stock=False, quantity=None, confirmed_at=price_import.created_at)

    Offer.objects.bulk_create(
        [
            Offer(
                branch_id=price_import.branch_id,
                product_id=row.product_id,
                price=row.price,
                quantity=row.quantity,
                in_stock=row.quantity != 0,
                # The data is as old as the upload, not as the confirmation.
                confirmed_at=price_import.created_at,
            )
            for row in rows
        ],
        update_conflicts=True,
        unique_fields=["branch", "product"],
        update_fields=["price", "quantity", "in_stock", "confirmed_at"],
        batch_size=1000,
    )
    price_import.status = PriceImport.Status.APPLIED
    price_import.applied_at = timezone.now()
    price_import.save(update_fields=["status", "applied_at"])
    return price_import


@transaction.atomic
def match_row(price_import, row, product):
    """A person picks the product; the choice is remembered for the next file."""
    # API imports are applied at once; their leftovers are matched for the next sync.
    if price_import.source != PriceImport.Source.API:
        _lock_preview(price_import)
    if row.status == ImportRow.Status.ERROR:
        raise APIError("row_has_errors", "Qatorda xato bor, faylni tuzating.")
    if price_import.rows.filter(product=product).exclude(pk=row.pk).exists():
        raise APIError("product_already_matched", "Bu dori boshqa qatorga moslangan.", 409)

    if row.code:
        kind, value = ProductAlias.Kind.CODE, row.code
    elif row.name:
        kind, value = ProductAlias.Kind.NAME, normalize(row.name)
    else:
        kind, value = ProductAlias.Kind.BARCODE, row.barcode
    ProductAlias.objects.update_or_create(
        organization=price_import.branch.organization,
        kind=kind,
        value=value,
        defaults={"product": product},
    )
    row.product, row.status, row.error = product, ImportRow.Status.MATCHED, ""
    row.save(update_fields=["product", "status", "error"])
    return row


def suggest_products(name, limit=5):
    """Look-alikes for a person to choose from. Never applied automatically."""
    words = [word for word in search_key(name).split() if len(word) > 2]
    if not words:
        return []
    candidates = Product.objects.filter(is_active=True, search_text__contains=words[0])[:100]
    target = search_key(name)
    return sorted(
        candidates,
        key=lambda p: SequenceMatcher(None, target, search_key(p.label)).ratio(),
        reverse=True,
    )[:limit]


# --- what users see ---------------------------------------------------------


def distance_km(lat1, lng1, lat2, lng2):
    lat1, lng1, lat2, lng2 = map(math.radians, (lat1, lng1, lat2, lng2))
    a = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2
    )
    return 2 * 6371 * math.asin(math.sqrt(a))


def public_offers(product, location=None, sort="price"):
    """Offers of approved, licensed pharmacies; fresh ones first, then by price or distance."""
    now = timezone.now()
    offers = list(
        Offer.objects.select_related("branch__organization").filter(
            product=product,
            in_stock=True,
            confirmed_at__gte=now - HIDE_AFTER,
            branch__is_active=True,
            branch__organization__status=Organization.Status.APPROVED,
            branch__organization__license_expires__gte=timezone.localdate(),
        )
    )
    trust = branch_trust({offer.branch_id for offer in offers})
    disputed = disputed_offers(offers)
    for offer in offers:
        offer.trust_score = trust[offer.branch_id]
        offer.is_disputed = offer.pk in disputed
        offer.is_stale = offer.confirmed_at < now - STALE_AFTER
        offer.above_max_price = bool(product.max_price and offer.price > product.max_price)
        offer.distance_km = None
        if location:
            branch = offer.branch
            offer.distance_km = round(distance_km(*location, branch.latitude, branch.longitude), 2)

    def key(offer):
        first = offer.distance_km if sort == "distance" else offer.price
        doubtful = offer.is_disputed or offer.trust_score < LOW_TRUST
        return (offer.is_stale, doubtful, first, offer.price, offer.pk)

    return sorted(offers, key=key)
