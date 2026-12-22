# Oila va a'zolar

Bitta foydalanuvchi bir vaqtda faqat bitta oilada bo'ladi. Hisobi yo'q a'zo ham bo'lishi mumkin (masalan, bola).

**Family obyekti** (`me` — sizning a'zo ID'ingiz; bu user ID emas):
```json
{
  "id": 1,
  "name": "Aliyevlar",
  "me": 1,
  "members": [
    {"id": 1, "name": "Javohir", "role": "admin", "monthly_limit": null, "has_account": true},
    {"id": 2, "name": "Malika", "role": "child", "monthly_limit": null, "has_account": false}
  ]
}
```
`role`: `admin` | `adult` | `elder` | `child`. `monthly_limit` — so'm yoki `null`.

## GET `family`
**200** Family. `403 no_family` — hali oilada emas.

## POST `family`
Yangi oila; yaratuvchi `admin` bo'ladi.
```json
{"name": "Aliyevlar", "member_name": "Javohir"}
```
**201** Family. `409 already_in_family`.

## PATCH `family` (admin)
```json
{"name": "Yangi nom"}
```
**200** Family.

## POST `family/members` (admin)
Hisobsiz a'zo qo'shish.
```json
{"name": "Malika", "role": "child", "monthly_limit": null}
```
**201** a'zo obyekti. `name` va `role` majburiy.

## PATCH `family/members/{id}` (admin)
`name`, `role`, `monthly_limit` dan istalgani. **200** a'zo obyekti.

## DELETE `family/members/{id}` (admin)
**204**. A'zo oiladan uziladi: dorilari jadvaldan chiqadi, moliya yozuvlari tarixda qoladi. Uzilgan foydalanuvchi keyingi so'rovlarda `403 no_family` oladi.

## POST `family/invites` (admin)
Yangi odam uchun `role`, mavjud hisobsiz a'zoga hisob ulash uchun `member_id` yuboring.
```json
{"role": "adult"}
```
```json
{"member_id": 2}
```
**201**
```json
{"code": "LLYZDNQJ", "role": "adult", "member": null, "expires_at": "2026-12-25T12:37:15+05:00"}
```
Kod 8 belgili, 72 soat amal qiladi va bir martalik. `member_id` berilsa, rol o'sha a'zodan olinadi. Telegram/SMS orqali yuborish — client vazifasi.

## POST `family/invites/accept`
```json
{"code": "LLYZDNQJ", "member_name": "Laylo"}
```
**200** Family. Kod katta-kichik harfga bog'liq emas. Mavjud a'zoga ulanishda `member_name` e'tiborga olinmaydi (lekin majburiy).

## Xato kodlari
| HTTP | code | Sabab |
|---|---|---|
| 409 | `already_in_family` | Allaqachon oilada |
| 400 | `invite_invalid` | Kod noto'g'ri, eskirgan yoki ishlatilgan |
| 409 | `member_has_account` | Bu a'zoda hisob bor |
| 400 | `member_not_found` | Bunday a'zo yo'q (URL dagi `{id}` uchun ham) |
| 409 | `last_admin` | Oxirgi adminni o'chirish yoki rolini tushirish mumkin emas |
