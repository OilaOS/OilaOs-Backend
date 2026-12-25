# Dori qidirish va narxlar

Login qilgan har qanday foydalanuvchi uchun; oilada bo'lish shart emas.

## GET `catalog/products?q=amlodipin 5`

`q` — kamida 2 belgi; savdo nomi va ta'sir etuvchi modda bo'yicha, barcha so'zlar qatnashishi kerak. Lotin, kirill va xalqaro yozuv **bir xil natija beradi** (`paratsetamol` = `Парацетамол` = `Paracetamol`), shuning uchun frontend so'zni o'girmasdan, foydalanuvchi yozganidek yuboradi. Imlo xatolari tuzatilmaydi. Sahifalanadi.

```json
{
  "count": 1, "next": null, "previous": null,
  "results": [{
    "id": 2, "label": "Amlodipin 5 mg tabletka №30", "name": "Amlodipin", "inn": "amlodipine",
    "strength": "5 mg", "form": "tabletka", "pack_size": 30, "manufacturer": "Namuna Pharm",
    "barcode": "4780000000002", "requires_prescription": true, "max_price": 20000
  }]
}
```
`max_price` — bir quti uchun chegara narx (so'm), ma'lum bo'lmasa `null`. `requires_prescription: true` bo'lsa "Retsept bilan beriladi" deb ko'rsating.

## GET `catalog/products/{id}/offers?lat=41.3&lng=69.25&sort=distance`

| Parametr | Izoh |
|---|---|
| `lat`, `lng` | ixtiyoriy, birga yuboriladi. Server 3 xonagacha yaxlitlaydi va saqlamaydi |
| `sort` | `price` (default) yoki `distance` (`lat`/`lng` majburiy) |

```json
{
  "count": 1, "next": null, "previous": null,
  "results": [{
    "id": 2, "price": 21000, "confirmed_at": "2026-12-23T17:00:57+05:00",
    "is_stale": false, "above_max_price": true, "distance_km": 4.21,
    "pharmacy": "Namuna dorixona", "branch": "Chilonzor filiali", "address": "Toshkent, Chilonzor 5",
    "phone": "+998712000000", "working_hours": "08:00-23:00",
    "latitude": 41.2856, "longitude": 69.2034, "license_number": "AA-0001"
  }]
}
```

- Faqat tasdiqlangan va litsenziyasi amaldagi dorixonalarning **mavjud** dorilari chiqadi. Qoldiq soni berilmaydi.
- `confirmed_at` ni har doim ko'rsating ("2 soat oldin tasdiqlangan").
- `is_stale: true` (72 soatdan eski) — ogohlantirish bilan ko'rsating; bunday takliflar ro'yxat oxirida turadi. 7 kundan eskisi chiqmaydi.
- `above_max_price: true` — "Chegara narxdan qimmat" belgisi.
- `distance_km` — to'g'ri chiziq bo'yicha masofa; `lat`/`lng` yuborilmasa `null`.
- Band qilish va sotib olish hali yo'q: qo'ng'iroq (`phone`) va xaritada ko'rsatish.
