# Dorini band qilish

Band qilish **sotib olish emas va to'lov yo'q**: dorixona dorini 24 soat ushlab turadi, odam borib 6 xonali kodni aytadi va o'sha yerda to'laydi. `product.requires_prescription: true` bo'lsa "Retseptni olib boring" deb ko'rsating.

Dorixona oila, a'zo, telefon yoki dori jadvalini **ko'rmaydi**.

## Holatlar

`pending` → `confirmed` → `completed`. Boshqa yakunlar: `rejected` (dorixona), `cancelled` (oila), `expired` (`pending` 24 soatda tasdiqlanmasa yoki `confirmed` 24 soatda olib ketilmasa).

## POST `reservations` → 201
```json
{"offer_id": 2, "quantity": 1, "medication_id": 5}
```
| Maydon | Izoh |
|---|---|
| `offer_id` | `catalog/products/{id}/offers` yoki `medications/refills` dagi taklif `id` si |
| `quantity` | qutilar soni, 1–10, default 1 |
| `medication_id` | ixtiyoriy. Kim uchun ekanini bildiradi: o'sha a'zo ham band qilishni va kodni ko'radi |

```json
{
  "id": 1, "code": "048213", "status": "pending", "quantity": 1, "price": 21000, "total": 21000,
  "product": { "...": "catalog.md dagi dori obyekti" },
  "medication_id": 5, "member_id": 2,
  "pharmacy": "Namuna dorixona", "branch": "Chilonzor filiali", "address": "Toshkent, Chilonzor 5", "phone": "+998712000000",
  "created_at": "2026-12-25T10:00:00+05:00", "expires_at": "2026-12-26T10:00:00+05:00"
}
```
`price` — band qilingan paytdagi bir quti narxi. `member_id` — kim band qilgan. `child` band qila va bekor qila olmaydi.

## GET `reservations` (sahifalanadi)
`admin`/`adult` oilaning hammasini, boshqalar o'zi qilgan yoki o'zi uchun qilinganlarini ko'radi.

## POST `reservations/{id}/cancel`
`pending` yoki `confirmed` holatida. Javob — band qilish obyekti.

Tasdiqlansa yoki rad etilsa `reservation` turidagi bildirishnoma keladi (`notifications.md`). Dori olingach zaxira o'zi oshmaydi: `PATCH medications/{id}` bilan `stock_count` ni yangilang.

## "Borib topolmadim": POST `catalog/offers/{offer_id}/not-found` → 204
Login qilgan har kim. Bir kishidan sutkasiga bitta hisoblanadi. Takliflarning `trust_score` va `is_disputed` maydonlariga ta'sir qiladi (`catalog.md`).

## Xato kodlari

| HTTP | code | Sabab |
|---|---|---|
| 404 | `offer_not_available` | Taklif yo'q yoki hozir ko'rinmaydi |
| 409 | `not_enough_stock` | Dorixonada buncha quti yo'q |
| 409 | `already_reserved` | Shu filialda shu dori allaqachon band |
| 409 | `too_many_reservations` | Oilada 5 tadan ko'p faol band qilish |
| 400 | `medication_not_found` | `medication_id` sizga ko'rinmaydi |
| 409 | `invalid_status` | Bu holatda amal mumkin emas (`details.status`) |
