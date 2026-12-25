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

## POST `catalog/scan` — qutidagi kodni o'qish
Skaner qaytargan satrni o'zgartirmasdan yuboring (shtrix-kod yoki DataMatrix, ichidagi GS belgisi bilan).
```json
{"code": "010478000000000221ABC123\u001d17270500"}
```
```json
{"gtin": "04780000000002", "expiry_date": "2027-05-31", "batch": "", "product": { "...": "katalog obyekti" }}
```
- `product: null` — katalogda topilmadi: nomni qo'lda kiritishni taklif qiling.
- `expiry_date: null` — kodda muddat yo'q (ko'p markirovka kodlarida bo'lmaydi): foydalanuvchidan so'rang.
- Javobdagi `product.id` va `expiry_date` ni `POST medications` ga `product_id` va `expiry_date` qilib yuboring.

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
    "is_stale": false, "is_disputed": false, "trust_score": 80, "above_max_price": true, "distance_km": 4.21,
    "pharmacy": "Namuna dorixona", "branch": "Chilonzor filiali", "address": "Toshkent, Chilonzor 5",
    "phone": "+998712000000", "working_hours": "08:00-23:00",
    "latitude": 41.2856, "longitude": 69.2034, "license_number": "AA-0001"
  }]
}
```

- Faqat tasdiqlangan va litsenziyasi amaldagi dorixonalarning **mavjud** dorilari chiqadi. Qoldiq soni berilmaydi.
- `confirmed_at` ni har doim ko'rsating ("2 soat oldin tasdiqlangan").
- `is_stale: true` (72 soatdan eski) — ogohlantirish bilan ko'rsating; bunday takliflar ro'yxat oxirida turadi. 7 kundan eskisi chiqmaydi.
- `trust_score` (0–100) — filialning so'nggi 30 kundagi ishonch bali: olib ketilgan band qilishlar oshiradi, rad etish va "topolmadim" pasaytiradi. Yangi filial 80. 50 dan pasti ro'yxatda pastga tushadi.
- `is_disputed: true` — dorixona tasdiqlaganidan keyin kamida 2 kishi topolmagan: ogohlantirib ko'rsating (pastda turadi).
- "Borib topolmadim" tugmasi va band qilish: `reservations.md`.
- `above_max_price: true` — "Chegara narxdan qimmat" belgisi.
- `distance_km` — to'g'ri chiziq bo'yicha masofa; `lat`/`lng` yuborilmasa `null`.
- To'lov va yetkazish yo'q.
