# Push bildirishnomalar va dori eslatmalari

Push Firebase Cloud Messaging (FCM) orqali yuboriladi (iOS, Android, web). Frontendga o'sha Firebase loyihasining client sozlamalari kerak. **Firebase hali ulanmagan**: test va lokal serverda push faqat logga yoziladi, ro'yxat API'si (`notifications`) esa to'liq ishlaydi.

## POST `devices` — qurilmani ro'yxatdan o'tkazish → **204**
Login'dan keyin va FCM identifikatori o'zgarganda chaqiring.
```json
{"token": "<FCM identifikatori>", "token_type": "fid", "platform": "ios"}
```
| Maydon | Qiymatlar |
|---|---|
| `token_type` | `fid` (Firebase installation ID, yangi SDK) yoki `token` (eski registration token) |
| `platform` | `ios` \| `android` \| `web` |

Shu identifikator boshqa hisobda bo'lsa, joriy foydalanuvchiga o'tadi.

## POST `devices/unregister` → **204**
```json
{"token": "<FCM identifikatori>"}
```
**Logout'dan oldin albatta chaqiring**, aks holda qurilmaga push kelaveradi.

## GET `notifications?unread=true`
Joriy a'zoning bildirishnomalari, yangilari birinchi, sahifalanadi. `unread` ixtiyoriy; o'qilmaganlar soni = `?unread=true` javobidagi `count`.
```json
{
  "count": 1, "next": null, "previous": null,
  "results": [{
    "id": 12,
    "kind": "dose_reminder",
    "title": "Dori ichish vaqti",
    "body": "Losartan 50 mg, 19:00",
    "data": {"type": "dose_reminder", "medication_id": "3", "date": "2026-12-22", "time": "19:00"},
    "created_at": "2026-12-22T19:00:12+05:00",
    "read_at": null
  }]
}
```

## POST `notifications/{id}/read` → **204**
## POST `notifications/read-all` → **204**

## Turlar

| `kind` | Qachon | Kimga |
|---|---|---|
| `dose_reminder` | Doza vaqtida | Dori ichuvchiga; hisobi bo'lmasa `admin`/`adult` larga |
| `dose_repeat` | +10 daqiqa, belgilanmagan bo'lsa | Dori ichuvchiga |
| `dose_missed` | +15 daqiqa, belgilanmagan bo'lsa | `admin`/`adult` larga (dorida `notify_family: true` bo'lsa) |
| `low_stock` | 09:00 dan keyin, kuniga bir marta | Dori ichuvchiga va `admin`/`adult` larga |
| `reservation` | Dorixona band qilishni tasdiqlasa yoki rad etsa | Band qilgan a'zoga va dori kimniki bo'lsa o'shanga (`data.reservation_id`) |
| `expiry` | 09:00 dan keyin: muddatga 30 kun qolganda bir marta, o'tgach yana bir marta | Dori ichuvchiga va `admin`/`adult` larga |

Vaqtlar taxminiy (±30 soniya). 60 daqiqadan eski doza uchun eslatma yuborilmaydi.

## Push payload

`title`, `body` va `data`. `data` dagi **hamma qiymat string**: `type`, `notification_id`, `medication_id`, hamda doza eslatmalarida `date`, `time`. `low_stock` da dorixonalarda taklif bo'lsa `product_id` ham keladi: bosilganda `GET medications/refills` ni oching.

Bosilganda: `date` va `time` bilan `POST medications/{medication_id}/doses` chaqiring (`medications.md`). "Keyinroq" tugmasi uchun server API'si hali yo'q; kerak bo'lsa client lokal eslatma qo'ysin.
