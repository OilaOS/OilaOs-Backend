# Kirish va profil

## POST `auth/otp/request`
SMS kod so'rash. Ro'yxatdan o'tish va kirish bir xil oqim.

```json
{"phone": "+998901112233"}
```
**204** (tanasiz). Kod 6 xonali, 3 daqiqa amal qiladi; faqat oxirgi yuborilgan kod ishlaydi.

| HTTP | code | Sabab |
|---|---|---|
| 400 | `validation_error` | Telefon `+998XXXXXXXXX` emas |
| 429 | `otp_cooldown` | Qayta yuborish 60 soniyadan keyin |
| 429 | `otp_limit` | Bitta raqamga soatiga 5 ta kod |
| 429 | `throttled` | Bitta IP dan `otp/request` va `otp/verify` jami soatiga 20 ta |

## POST `auth/otp/verify`
```json
{"phone": "+998901112233", "code": "123456"}
```
**200**
```json
{
  "access": "<jwt>",
  "refresh": "<jwt>",
  "is_new_user": true,
  "user": {"id": 1, "phone": "+998901112233", "full_name": ""}
}
```
| HTTP | code | Sabab |
|---|---|---|
| 400 | `otp_invalid` | Kod noto'g'ri |
| 400 | `otp_expired` | Eskirgan yoki ishlatilgan: yangisini so'rang |
| 429 | `otp_attempts` | 5 marta xato: yangi kod so'rang |
| 403 | `user_inactive` | Hisob bloklangan |

## POST `auth/token/refresh`
```json
{"refresh": "<jwt>"}
```
**200** `{"access": "<jwt>", "refresh": "<jwt>"}`

`access` 30 daqiqa, `refresh` 30 kun. **Har refresh da yangi `refresh` keladi, eskisi bekor bo'ladi** — yangisini albatta saqlang. Bir vaqtda ikkita parallel refresh yubormang. Xato: `401 token_not_valid` → qayta login.

## POST `auth/logout`
`Authorization` kerak.
```json
{"refresh": "<jwt>"}
```
**204**. Xato: `400 token_not_valid`. `access` token muddati tugaguncha amal qiladi, shuning uchun uni clientdan o'chiring.

## GET / PATCH `me`
```json
{"id": 1, "phone": "+998901112233", "full_name": "Javohir Aliyev"}
```
PATCH orqali faqat `full_name` o'zgaradi. Oila ichidagi ism alohida (`family.md`).
