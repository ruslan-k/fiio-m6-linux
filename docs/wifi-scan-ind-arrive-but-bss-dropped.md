# Подтверждено: 7 × MLME_SCAN_IND пришли, но 0 BSS в cfg80211

ID FAPI сверены с локальным `drivers/net/wireless/scsc/fapi.h`:
```
606: #define MLME_ADD_SCAN_REQ    0x2005
646: #define MLME_ADD_SCAN_CFM    0x2105
690: #define MLME_SCAN_IND        0x2300
691: #define MLME_SCAN_DONE_IND   0x2301
```

Декод записей sampler с одного `TRIGGER_SCAN` (см. `wifi-hip4-sampler-live.md`):

| p1 | ID | сигнал | сколько |
|---|---|---|---|
| 0x20 TX | 0x2005 | MLME_ADD_SCAN_REQ | 1 |
| 0x21 RX | 0x2105 | MLME_ADD_SCAN_CFM | 1 |
| 0x21 RX | 0x2300 | MLME_SCAN_IND | 7 |
| 0x21 RX | 0x2301 | MLME_SCAN_DONE_IND | 1 |

## Что это доказывает

1. `ADD_SCAN_REQ` **ушёл** в прошивку.
2. `ADD_SCAN_CFM` **вернулся**.
3. **Семь `MLME_SCAN_IND` пришли** — то есть прошивка отдала результаты скана.
4. `SCAN_DONE_IND` пришёл — сканирование завершено.
5. При этом `GET_SCAN` отдаёт `bss=0`.

Значит потеря находится **между приёмом `MLME_SCAN_IND` в HIP4 и
`cfg80211_inform_bss_frame`**. Это узкая, локализуемая точка, и она не в прошивке, не в
регдомене, не в форме netlink-запроса.

## Противоречие, которое надо закрыть честно

В отчёте `wifi-hip4-sampler-live.md` я написал «8 × p1=0x21», но перечислил 9 записей
(1 CFM + 7 IND + 1 DONE). Число 8 — из счётчика по p1, где часть записей могла попасть
вне окна чтения. Точные количества нужно перепроверить на полном дампе, не догадкой.

## Следующий шаг

Читать `rx.c`/`mlme.c` на пути `MLME_SCAN_IND -> cfg80211_inform_bss_frame`: какие условия
отбрасывают кадр без следа (несовпадение `scan_id`, размер `size`, `fapi_get_expected_size`).
Гипотеза-фаворит: `fapi_get_expected_size` считает размер по таблице этого ядра и
не совпадает с тем, что реально прислала прошивка 2018 года — кадр тихо отбрасывается.
