# Dorixona kabineti

Dorixona xodimlari uchun API. Kirish oddiy foydalanuvchidagidek SMS kod bilan (`auth.md`); oilada bo'lish shart emas.

## Oqim

1. `POST pharmacy/organizations` — ro'yxatdan o'tish. Status `pending`.
2. OilaOS moderatori litsenziyani tekshirib `approved` qiladi.
3. `POST pharmacy/branches` — filial qo'shish.
4. `POST pharmacy/imports` — prays faylini yuklash, moslanmagan qatorlarni hal qilish, `apply`.

`pending` holatida ham filial va prays tayyorlash mumkin, lekin foydalanuvchilarga **ko'rinmaydi**. `blocked` dorixona faqat o'qiy oladi.

## Rollar

| | `owner` | `pharmacist` |
|---|---|---|
| Dorixona ma'lumoti va filiallar | o'qish va o'zgartirish | faqat o'qish |
| Xodimlar | boshqarish | ro'yxat yopiq, faqat o'zini o'chirish |
| Prays yuklash, takliflarni o'zgartirish | ✅ | ✅ |

Bir telefon raqami faqat bitta dorixonada xodim bo'ladi.

## POST `pharmacy/organizations` → 201

```json
{"name": "Namuna dorixona", "tin": "301234567", "license_number": "AA-0001", "license_expires": "2028-01-01"}
```
`tin` — STIR, 9 raqam. Javob (`GET pharmacy/me` ham shu ko'rinishda):
```json
{
  "organization": {"id": 1, "name": "Namuna dorixona", "tin": "301234567", "license_number": "AA-0001", "license_expires": "2028-01-01", "status": "pending"},
  "role": "owner",
  "staff_id": 1
}
```

## PATCH `pharmacy/me` (owner)

`name`, `tin`, `license_number`, `license_expires`. **Tasdiqlangan dorixona shulardan birini o'zgartirsa, status yana `pending` bo'ladi** va qayta tasdiqlanguncha qidiruvda ko'rinmaydi. Saqlashdan oldin foydalanuvchini ogohlantiring. `status` ni o'zgartirib bo'lmaydi.

## Filiallar

`GET pharmacy/branches`, `POST pharmacy/branches` (owner), `GET`/`PATCH pharmacy/branches/{id}`.

```json
{"name": "Chilonzor filiali", "address": "Toshkent, Chilonzor 5", "latitude": 41.2856, "longitude": 69.2034, "phone": "+998712000000", "working_hours": "08:00-23:00"}
```
O'chirish yo'q: `{"is_active": false}` filialni qidiruvdan yashiradi.

## Xodimlar

- `GET pharmacy/staff` (owner)
- `POST pharmacy/staff` (owner) — `{"phone": "+998900000003", "role": "pharmacist"}`. Xodim shu raqam bilan SMS kod orqali kiradi.
- `DELETE pharmacy/staff/{id}` → 204. Har kim o'zini o'chira oladi (o'z `id` si — `pharmacy/me` dagi `staff_id`); boshqani faqat `owner`. Oxirgi `owner` o'chirilmaydi.

## Prays import

### 1. POST `pharmacy/imports` → 201 (`multipart/form-data`)

| Maydon | Izoh |
|---|---|
| `branch_id` | majburiy |
| `file` | `.csv` yoki `.xlsx`, 5 MB gacha, 20 000 qatorgacha. XLSX'da birinchi varaq. CSV: UTF-8 yoki Windows-1251; ajratuvchi `;` `,` yoki tab |
| `mapping` | ixtiyoriy JSON matn: `{"name": "Tovar", "price": "Sotuv", "barcode": "EAN", "code": "Art", "quantity": "Ost"}` |

Bu so'rov takliflarni **o'zgartirmaydi**, faqat tekshiradi.

Majburiy ustunlar: narx va (nom yoki shtrix-kod). Odatiy sarlavhalar (`Nomi`, `Narxi`, `Qoldiq`, `Наименование`, `Цена`, `Остаток`, `Штрихкод`, `Код`, …) o'zi aniqlanadi. Aniqlanmasa `columns_unmapped` qaytadi, `details.headers` da fayl sarlavhalari bor: moslash oynasini ko'rsatib, `mapping` bilan qayta yuboring. Moslama eslab qolinadi.

Narx — butun so'm: `12500`, `12 500`, `12500,00`, `12.500` qabul qilinadi. `quantity` — qutilar soni; `0` = mavjud emas.

```json
{
  "id": 1, "branch_id": 1, "filename": "prays.xlsx", "status": "preview",
  "created_at": "2026-12-23T17:00:57+05:00", "applied_at": null,
  "summary": {"total": 3, "matched": 1, "unmatched": 1, "error": 1, "will_be_out_of_stock": 0}
}
```

### 2. GET `pharmacy/imports/{id}/rows?status=unmatched`

Sahifalanadi. `status`: `matched` | `unmatched` | `error` (ixtiyoriy). `number` — fayldagi qator raqami.
```json
{
  "id": 2, "number": 3, "name": "Amlodipin tab 5 mg N30", "barcode": "", "code": "A-5",
  "price": 21000, "quantity": 4, "status": "unmatched", "error": "", "product": null,
  "suggestions": [{"id": 2, "label": "Amlodipin 5 mg tabletka №30", "...": "catalog.md dagi dori obyekti"}]
}
```
`suggestions` faqat taklif. **Avtomatik tanlamang**: doza (5 mg / 10 mg) farqini xodim tasdiqlashi kerak. Ro'yxatda bo'lmasa `GET catalog/products?q=` bilan qidiring.

### 3. POST `pharmacy/imports/{id}/rows/{row_id}/match`

```json
{"product_id": 2}
```
Tanlov shu dorixona uchun eslab qolinadi (`code` bo'yicha, u bo'lmasa nom bo'yicha). Noto'g'ri moslangan qatorni ham shu bilan tuzatish mumkin.

### 4. POST `pharmacy/imports/{id}/apply`

```json
{"confirm_removals": false}
```
- Moslangan qatorlar takliflarga yoziladi. `unmatched` va `error` qatorlar o'tkazib yuboriladi.
- **Faylda yo'q dorilar shu filialda "mavjud emas" bo'ladi**, ya'ni fayl to'liq prays bo'lishi kerak. Nechtaligi `summary.will_be_out_of_stock` da.
- Mavjud dorilarning yarmidan ko'pi yo'qolsa `409 too_many_removals` (`details`: `will_be_out_of_stock`, `in_stock`). Foydalanuvchidan tasdiq olib `{"confirm_removals": true}` yuboring.
- Takliflarning tasdiqlangan vaqti fayl **yuklangan** vaqt bo'ladi.

`GET pharmacy/imports` (tarix), `GET pharmacy/imports/{id}`.

## Takliflar (narx va mavjudlik)

- `GET pharmacy/offers?branch_id=1`
- `POST pharmacy/offers` → 200 — bitta dorini qo'shish yoki almashtirish: `{"branch_id": 1, "product_id": 2, "price": 21000, "quantity": 4}`.
- `PATCH pharmacy/offers/{id}` — `price`, `quantity`, `in_stock`. **Bo'sh PATCH `{}` ham narxni "hozir tasdiqlandi" deb yangilaydi.**

Taklif 72 soatdan keyin "eskirgan" deb belgilanadi, 7 kundan keyin qidiruvdan yashiriladi. Kabinetda buni eslatib turing.

`GET pharmacy/branches`, `staff`, `offers`, `imports` va `rows` sahifalanadi (50 tadan).

## Band qilishlar

- `GET pharmacy/reservations?status=pending&branch_id=1&code=048213` (hammasi ixtiyoriy)
- `POST pharmacy/reservations/{id}/confirm` — dorini ajratib qo'ying; mijozga kod yuboriladi.
- `POST pharmacy/reservations/{id}/reject`
- `POST pharmacy/reservations/{id}/complete` — mijoz kodni aytib olib ketganda.

Javobda `id, code, status, quantity, price, total, product, branch_id, created_at, expires_at`. Mijoz ma'lumoti **yo'q**. Javobsiz `pending` 24 soatda `expired` bo'ladi. Rad etish filialning ishonch balini pasaytiradi, `complete` oshiradi. Yangi band qilish haqida push yo'q: ro'yxatni vaqti-vaqti bilan so'rang.

## Talab hisoboti: GET `pharmacy/demand`

Faqat tasdiqlangan va litsenziyasi amaldagi dorixona.
```json
{
  "upcoming": [{"product": { "...": "dori obyekti" }, "families": 15, "in_my_offers": false}],
  "not_found_searches": [{"query": "ioqdori", "users": 10}]
}
```
- `upcoming` — 7 kun ichida dorisi tugaydigan oilalar soni (butun tizim bo'yicha, hudud yo'q).
- `not_found_searches` — 30 kunda topilmagan qidiruvlar. `query` soddalashtirilgan yozuvda (lotin, kichik harf).
- 10 dan kam bo'lgan guruh ko'rsatilmaydi, sonlar 5 ga pastga yaxlitlanadi.

## Narxlarni API orqali yuborish (1C va boshqa tizimlar)

### Kalit (owner)
- `POST pharmacy/api-keys` `{"name": "1C"}` → 201; javobdagi `key` **faqat bir marta** ko'rsatiladi.
- `GET pharmacy/api-keys`, `DELETE pharmacy/api-keys/{id}` → 204. Ko'pi bilan 5 ta faol kalit.

### POST `pharmacy/sync/prices`
`Authorization: Api-Key <key>` (Bearer token bu yerda ishlamaydi).
```json
{
  "branch_id": 1,
  "full": false,
  "items": [{"barcode": "4780000000002", "code": "A-5", "name": "Amlodipin 5 mg", "price": 21000, "quantity": 4}]
}
```
- `items` 1–5000 ta; `price` majburiy, `barcode`/`code`/`name` dan kamida bittasi.
- So'rov darhol qo'llanadi. Javob — import obyekti (`source: "api"`); moslanmaganlarni `pharmacy/imports/{id}/rows` dan ko'rib `match` qiling, keyingi yuborishda o'zi moslanadi.
- `full: false` (default) — faqat yuborilganlar yangilanadi. `full: true` — ro'yxatda yo'qlar "mavjud emas" bo'ladi; yarmidan ko'pi yo'qolsa `409 too_many_removals`, tasdiqlash uchun `confirm_removals: true`.

## Xato kodlari

| HTTP | code | Qachon |
|---|---|---|
| 403 | `no_organization` | Foydalanuvchi dorixona xodimi emas |
| 403 | `organization_blocked` | Bloklangan dorixona o'zgartirmoqchi |
| 403 | `forbidden` | Faqat `owner` uchun |
| 409 | `already_staff` | Raqam allaqachon xodim |
| 409 | `tin_taken` | STIR band |
| 409 | `last_owner` | Oxirgi egani o'chirib bo'lmaydi |
| 400 | `branch_not_found` | Filial sizniki emas |
| 400 | `unsupported_file`, `unreadable_file`, `empty_file`, `file_too_large`, `too_many_rows` | Fayl muammosi |
| 400 | `columns_unmapped` | Ustunlar aniqlanmadi |
| 400 | `nothing_to_apply` | Moslangan qator yo'q |
| 400 | `row_has_errors` | Xatoli qatorni moslab bo'lmaydi |
| 409 | `product_already_matched` | Dori boshqa qatorga moslangan |
| 409 | `import_already_applied` | Qo'llangan |
| 409 | `import_outdated` | Yangiroq fayl qo'llangan |
| 409 | `too_many_removals` | Tasdiq kerak |
| 401 | `invalid_api_key` | Kalit noto'g'ri, o'chirilgan yoki dorixona bloklangan |
| 409 | `too_many_api_keys` | 5 ta faol kalit bor |
| 409 | `invalid_status` | Band qilish bu holatda o'zgarmaydi |
| 403 | `not_approved` | Talab hisoboti faqat tasdiqlanganlarga |
