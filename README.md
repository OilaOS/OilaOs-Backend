# OilaOS API

Frontend uchun to'liq API hujjati. Bu branchda kod yo'q, faqat hujjatlar.

| Fayl | Mazmuni |
|---|---|
| [auth.md](auth.md) | SMS kod bilan kirish, tokenlar, profil |
| [family.md](family.md) | Oila, a'zolar, rollar, taklif kodi |
| [medications.md](medications.md) | Dorilar, kunlik jadval, doza belgilash |
| [finance.md](finance.md) | Xarajat/daromad va oylik hisobot |
| [notifications.md](notifications.md) | Push, dori eslatmalari, bildirishnomalar ro'yxati |
| [catalog.md](catalog.md) | Dori qidirish, dorixonalardagi narxlar |
| [reservations.md](reservations.md) | Dorini band qilish, "topolmadim" |
| [pharmacies.md](pharmacies.md) | Dorixona kabineti: filial, prays import, band qilishlar, talab hisoboti, narx API |
| [openapi.yaml](openapi.yaml) | OpenAPI 3 schema (client generatsiya qilish uchun) |
| [CHANGELOG.md](CHANGELOG.md) | O'zgarishlar tarixi |

## Umumiy qoidalar

- **Base URL (test server):** `https://oila-api.thesofmebel.uz/api/v1/`. Swagger: <https://oila-api.thesofmebel.uz/api/docs/>. Lokal: `http://localhost:8000/api/v1/`.
- **Test server:** SMS hali yuborilmaydi. Kirish uchun `auth/otp/verify` ga beriladigan vaqtinchalik test kodini backend'dan so'rang (hujjatga yozilmaydi). Ma'lumotlar sinov uchun, haqiqiy shaxsiy ma'lumot kiritmang.
- **Format:** JSON (`Content-Type: application/json`). Yagona istisno: prays fayli `multipart/form-data` bilan yuklanadi.
- **URL oxirida `/` qo'yilmaydi.**
- **Autentifikatsiya:** `Authorization: Bearer <access>`. Faqat `auth/otp/*` va `auth/token/refresh` ochiq.
- **Vaqt:** ISO 8601, `Asia/Tashkent` (`+05:00`). Sana `YYYY-MM-DD`, doza vaqti `HH:MM`.
- **Pul:** butun so'm (integer), tiyinsiz.
- **CORS:** test va lokal serverda `http://localhost:3000` va `http://localhost:5173` ochiq; boshqa manzil kerak bo'lsa backendga ayting.

## Xatolar

Barcha API xatolari bir xil ko'rinishda:

```json
{"error": {"code": "otp_invalid", "message": "Kod noto'g'ri.", "details": null}}
```

Mantiqni **`code`** bo'yicha quring, `message` bo'yicha emas: ba'zi tizim xabarlari inglizcha va o'zgarishi mumkin.

| HTTP | code | Qachon |
|---|---|---|
| 400 | `validation_error` | Maydon xatosi; `details` = `{"maydon": ["xabar"]}` |
| 401 | `not_authenticated` | Token yuborilmagan |
| 401 | `token_not_valid` | Token eskirgan yoki yaroqsiz: refresh qiling |
| 403 | `no_family` | Foydalanuvchi hali oilada emas: oila yaratish/qo'shilish ekraniga yo'naltiring |
| 403 | `forbidden` | Rol ruxsat bermaydi |
| 404 | `not_found` | Obyekt yo'q yoki sizga ko'rinmaydi |
| 429 | `throttled` | IP bo'yicha so'rovlar limiti |

Modulga xos kodlar tegishli faylda.

## Sahifalash

`GET medications`, `GET finance/transactions`, `GET notifications` va `GET reservations` sahifalanadi (50 tadan, `?page=2`):

```json
{"count": 1, "next": null, "previous": null, "results": []}
```

Qolgan ro'yxatlar (`medications/schedule`, oila a'zolari) sahifalanmaydi.

## Rollar

| | admin | adult | elder | child |
|---|---|---|---|---|
| Oila va a'zolarni boshqarish, taklif qilish | ✅ | — | — | — |
| Barcha a'zolar dorilari | ✅ | ✅ | — | — |
| O'z dorisini qo'shish/o'zgartirish | ✅ | ✅ | ✅ | — |
| O'z dozasini belgilash | ✅ | ✅ | ✅ | ✅ |
| Barcha moliya yozuvlari | ✅ | ✅ | — | — |
| O'z moliya yozuvlari | ✅ | ✅ | ✅ | — |

`elder` — 70+ soddalashtirilgan rejim; UI ni shu rol bo'yicha almashtiring.

## Foydalanuvchi oqimi

1. `auth/otp/request` → `auth/otp/verify`.
2. `GET family`. Javob `403 no_family` bo'lsa: `POST family` (yangi oila) yoki `POST family/invites/accept` (taklif kodi).
3. Keyin qolgan bo'limlar.

## Hali tayyor emas

Eslatmani kechiktirish (snooze), kommunal, qarzlar, jamg'arma, kartalar balansi, dori yetkazish va onlayn to'lov, tibbiy arxiv, kalendar, OilaOS Plus obunasi. Firebase (push) va haqiqiy SMS yuborish ham hali ulanmagan.
