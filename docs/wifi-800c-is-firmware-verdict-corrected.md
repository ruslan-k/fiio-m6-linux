# Поправка: за окно CONNECT в FAPI нет ни одного TX — и `connect failed` в dmesg тоже нет

Продолжение `docs/wifi-connect-with-bssid-no-fapi-req.md`. Перепроверил две вещи, на которых
мог ошибиться.

## 1. Декодирование sampler — было верным

`hip4.c:1476`: `SCSC_HIP4_SAMPLER_SIGNAL_CTRLTX(minor, (id & 0xff00) >> 8, id & 0xff)`.
Значит `record = (0x20<<24)|(0<<16)|((id>>8)&0xff)<<8|(id&0xff)`, то есть id = `p3:p4`.
Мой прежний разбор `0x200b` был верным, ошибочного декодирования нет.

Пересчёт прогона `9007a937`:

```
TX ids:  1 × 0x2005   (ADD_SCAN_REQ)
RX ids: 10 × 0x2300 (SCAN_IND), 1 × 0x2105 (ADD_SCAN_CFM)
```
Ни `0x200b`, ни `0x210b`, ни `ADD_VIF`-пары после CONNECT.

## 2. `slsi_mlme_connect` вернул успех — иначе была бы строка

`cfg80211_ops.c:952-957`:
```c
r = slsi_mlme_connect(sdev, dev, sme, channel, bssid);
if (r != 0) {
        SLSI_NET_ERR(dev, "connect failed: %d\n", r);
```
В dmesg за прогон **нет** ни `connect failed:`, ни `add_vif failed`,
ни `Action frame registration failed`, ни `qosInfo MIB write failed`.
Значит весь блок `ADD_VIF → register_action_frame → boost → uapsd → mlme_connect` прошёл без ошибок.

## 3. Откуда тогда `0x800C` через 5.1 с

`mlme.c:2345`:
```c
cfm = slsi_mlme_req_cfm(sdev, dev, req, MLME_CONNECT_CFM);
if (!cfm) return -EIO;
```
`-EIO` дал бы `connect failed: -5`. Его нет — значит `cfm` пришёл.

То есть `MLME_CONNECT_REQ` **отправлялся**, прошивка ответила `CONNECT_CFM`, а затем — через 5.1 с —
прислала `CONNECT_IND` с `0x800C`. Сэмплер эти две записи не поймал: 1288 записей за 10 с, в
основном `p1=0x05`/`0x27` (FIFO-шум), то есть CTRL-события могли вытесняться из kfifo.

## Вывод

Причина не в отсутствии запроса. Прошивка получает CONNECT, принимает его CFM, и через ~5 с
отвечает `0x800C`. Это её собственный вердикт, а его деталь `HOST_REQUEST_FAILED` в
`fapi.h:422` не конкретизирует.

## Ограничение

Сэмплер ненадёжен для CTRL-событий на длинных окнах (1288 записей, FIFO overflow). Утверждение
«REQ отправлялся» выведено косвенно — из отсутствия `connect failed` — а не прямой записью в
сэмплере. Прямое подтверждение требует чтения stream без overflow (уменьшить источник шума
через `sample_*` gate) или stock-лога с тем же CONNECT.

## Что это меняет

`0x800C` — не таймаут драйвера, как я написал в прошлом отчёте. Это ответ прошивки на реально
доставленный запрос. Прошлый отчёт отзываю в этой части.
