# Moliya (qo'lda kiritish)

`admin`/`adult` oilaning barcha yozuvlarini ko'radi, `elder` faqat o'zinikini, `child` uchun butun bo'lim `403 forbidden`.

**Transaction obyekti**
```json
{
  "id": 1,
  "member_id": 1,
  "created_by": 1,
  "type": "expense",
  "amount": 285000,
  "category": "food",
  "payment_method": "uzcard",
  "note": "Korzinka",
  "occurred_at": "2026-12-22T12:37:15+05:00",
  "client_id": "e2a3ca91-7106-484e-9a63-2a5a3f47fc4e"
}
```
| Maydon | Izoh |
|---|---|
| `type` | `expense` \| `income` (majburiy) |
| `amount` | 1 … 10¹² so'm (majburiy) |
| `category` | `food` \| `utilities` \| `health` \| `debt` \| `salary` \| `other` (majburiy) |
| `payment_method` | `cash` (default) \| `uzcard` \| `humo` — faqat belgi, karta balansi yo'q |
| `member_id` | Kimning yozuvi; default siz. `elder` faqat o'ziga |
| `occurred_at` | Default hozir |
| `note` | 200 belgigacha |
| `client_id` | Client yaratadigan UUID |

## POST `finance/transactions`
**201** yangi yozuv.

**Offline va qayta yuborish:** har yangi yozuv uchun bitta `client_id` yarating va qayta urinishda o'shani yuboring. Server dublikat yaratmaydi: **200** va avval saqlangan yozuv qaytadi (tana farq qilsa ham). `409 client_id_conflict` — bu ID sizga ko'rinmaydigan yozuvga tegishli.

## GET `finance/transactions`
Filtrlar (hammasi ixtiyoriy): `month=2026-12`, `member_id`, `category`, `type`. Yangilari birinchi, sahifalanadi.

## GET / PATCH / DELETE `finance/transactions/{id}`
`admin` istalgan yozuvni, boshqalar faqat o'ziga tegishli yoki o'zi kiritgan yozuvni o'zgartiradi (`403 forbidden`). `client_id` o'zgarmaydi. DELETE → **204** (butunlay o'chadi).

## GET `finance/summary?month=2026-12`
`month` default joriy oy.
```json
{
  "month": "2026-12",
  "income": 0,
  "expense": 285000,
  "balance": -285000,
  "by_category": [{"category": "food", "total": 285000}],
  "by_member": [
    {"member_id": 1, "name": "Javohir", "expense": 285000, "monthly_limit": null},
    {"member_id": 2, "name": "Malika", "expense": 0, "monthly_limit": 500000}
  ]
}
```
`balance` = shu oydagi `income` − `expense` (hamyon balansi emas). `by_category` faqat xarajatlar. `elder` uchun hamma sonlar faqat o'ziniki. Limitdan oshish bloklanmaydi.
