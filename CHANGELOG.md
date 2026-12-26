# O'zgarishlar

## 2026-12-26
- Test server ishga tushdi: `https://oila-api.thesofmebel.uz` ([README.md](README.md)). API o'zgarmadi.

## 2026-12-25 — 1.4.0
- Yangi: dorini band qilish va "topolmadim" ([reservations.md](reservations.md)).
- Takliflarda `trust_score` va `is_disputed` ([catalog.md](catalog.md)).
- Dorixona: band qilishlar, talab hisoboti, API kalit va narx sinxronlash ([pharmacies.md](pharmacies.md)).
- Import obyektida `source`: `file` | `api`. Faqat kod bilan kelgan qator endi xato emas.
- Yangi bildirishnoma turi `reservation`.

## 2026-12-25 — 1.3.0
- Dori obyektiga `product_id`, `product`, `expiry_date` qo'shildi; `product_id` berilsa `name` ixtiyoriy ([medications.md](medications.md)).
- Yangi: `medications/refills` — tugayotgan dorilar va dorixona takliflari.
- Yangi: `catalog/scan` — qutidagi kodni o'qish ([catalog.md](catalog.md)).
- Yangi bildirishnoma turi `expiry`; `low_stock` `data` da `product_id` kelishi mumkin ([notifications.md](notifications.md)). Frontend noma'lum `kind` da ham ishlashi kerak.

## 2026-12-23 — 1.2.1
- `catalog/products?q=` lotin va kirill yozuvini birlashtiradi ([catalog.md](catalog.md)). So'rov va javob shakli o'zgarmadi.

## 2026-12-23 — 1.2.0
- Yangi: dori qidirish va dorixona narxlari ([catalog.md](catalog.md)).
- Yangi: dorixona kabineti, `pharmacy/*` ([pharmacies.md](pharmacies.md)).
- Mavjud endpointlar o'zgarmadi.

## 2026-12-22 — 1.1.0
- Yangi: `devices`, `devices/unregister`, `notifications`, `notifications/{id}/read`, `notifications/read-all` ([notifications.md](notifications.md)).
- Dori obyektiga `notify_family` maydoni qo'shildi (default `true`).

## 2026-12-22 — 1.0.0
Birinchi versiya: SMS kod bilan kirish, oila/rollar/taklif, dorilar va doza belgilash, qo'lda xarajat/daromad va oylik hisobot.
