# Dorilar

`admin`/`adult` barcha a'zolar dorilarini ko'radi; `elder`/`child` faqat o'zinikini. Ko'rinmaydigan dori `404`.

**Medication obyekti**
```json
{
  "id": 1,
  "member_id": 2,
  "product_id": null,
  "product": null,
  "name": "Vitamin D3",
  "dosage": "2000 IU",
  "times": ["08:00", "19:00"],
  "meal_relation": "after",
  "stock_count": 30,
  "units_per_dose": 1,
  "low_stock_days": 3,
  "notify_family": true,
  "start_date": "2026-12-22",
  "end_date": null,
  "expiry_date": "2027-02-28",
  "days_left": 15,
  "low_stock": false
}
```
| Maydon | Izoh |
|---|---|
| `member_id` | Kim ichadi (majburiy) |
| `product_id` | Katalogdagi dori (`catalog.md`), ixtiyoriy. Uzish uchun `null`. Noma'lum ID → `400 product_not_found` |
| `product` | Faqat o'qish uchun: katalog obyekti yoki `null` |
| `name` | 150 belgigacha. `product_id` berilsa ixtiyoriy (katalogdan olinadi), aks holda majburiy |
| `dosage` | Ixtiyoriy matn. `name` yuborilmasa, `dosage` ham katalogdan olinadi |
| `times` | Majburiy, 1–12 ta `HH:MM`; server saralaydi va takrorlarini olib tashlaydi |
| `meal_relation` | `before` \| `after` \| `any` (default) |
| `stock_count` | Qutidagi dona; `null` — hisoblanmaydi |
| `units_per_dose` | 1–100, default 1 |
| `low_stock_days` | Necha kun qolganda ogohlantirish, default 3 |
| `notify_family` | Doza 15 daqiqada belgilanmasa oilaga xabar berish, default `true` |
| `start_date` | Default bugun |
| `end_date` | `null` — muddatsiz |
| `expiry_date` | Uydagi qutining yaroqlilik muddati, ixtiyoriy |
| `days_left`, `low_stock` | Faqat o'qish uchun; `stock_count` `null` bo'lsa `days_left` = `null` |

## GET `medications` — ro'yxat (sahifalanadi)
## POST `medications` — qo'shish → **201**
`elder` faqat o'ziga qo'sha oladi, `child` qo'sha olmaydi (`403 forbidden`).
## GET / PATCH `medications/{id}`
## DELETE `medications/{id}` → **204**
Ro'yxatdan yo'qoladi, ichilgan dozalar tarixi saqlanadi.

## GET `medications/refills?lat=41.3&lng=69.25&sort=distance`
Tugayotgan dorilar (`low_stock: true`, kursi tugamagan) va har biriga 3 tagacha dorixona taklifi. Sahifalanmaydi. Parametrlar `catalog/products/{id}/offers` bilan bir xil (`catalog.md`).
```json
[
  {"medication": { "...": "Medication obyekti" }, "offers": [ { "...": "taklif obyekti, catalog.md" } ]}
]
```
- `offers: []` — dori katalogga bog'lanmagan (`product_id: null`) yoki hozir hech qayerda yo'q.
- `lat`/`lng` — qaysi joy atrofidan qidirish. Boshqa shahardagi ota-ona uchun **ularning** manzilini yuborish mumkin. Server saqlamaydi, dorixona kim so'raganini bilmaydi.

## GET `medications/schedule?date=2026-12-22&member_id=2`
Ikkala parametr ixtiyoriy (`date` default bugun). Vaqt bo'yicha saralangan massiv:
```json
[
  {
    "medication_id": 1, "member_id": 2, "name": "Vitamin D3", "dosage": "2000 IU",
    "meal_relation": "after", "date": "2026-12-22", "time": "08:00",
    "status": "overdue", "log_id": null
  }
]
```
`status`: `pending` (vaqti kelmagan) | `overdue` (vaqti o'tgan, belgilanmagan) | `taken` | `skipped`.

## POST `medications/{id}/doses` — dozani belgilash
```json
{"date": "2026-12-22", "time": "08:00", "status": "taken"}
```
`status`: `taken` | `skipped`. **201**
```json
{"id": 1, "medication": 1, "date": "2026-12-22", "time": "08:00", "status": "taken", "marked_by": 1, "created_at": "2026-12-22T12:37:15+05:00"}
```
`marked_by` — a'zo ID. `taken` bo'lsa `stock_count` kamayadi.

**Ikki marta ichishdan himoya:** shu doza allaqachon belgilangan bo'lsa **409**:
```json
{"error": {"code": "dose_already_logged", "message": "Bu doza allaqachon belgilangan.",
  "details": {"log_id": 1, "status": "taken", "marked_by": "Javohir", "marked_at": "2026-12-22T12:37:15+05:00"}}}
```
UI da buni xato emas, "Javohir allaqachon belgilagan" deb ko'rsating. Offline navbatni qayta yuborishda ham shu javob keladi.

| HTTP | code | Sabab |
|---|---|---|
| 400 | `unknown_dose_time` | `time` dori jadvalida yo'q |
| 400 | `future_dose` | Kelajak sanasi |
| 400 | `dose_out_of_course` | Sana kursdan tashqarida |

## DELETE `medications/{id}/doses/{log_id}` — bekor qilish → **204**
Dorini ko'ra oladigan har kim bekor qila oladi; zaxira qaytariladi.
