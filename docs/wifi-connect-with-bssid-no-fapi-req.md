# CONNECT с BSSID: ACK=0, отказ через 5 с, `MLME_CONNECT_REQ` не ушёл, AP ничего не видел

Boot `9007a937-e49f-423e-bd93-b59fa7c4c8f8`. AP `M6TEST` `be:72:be:fb:e8:a9`, 2432 МГц, открытый.
Фикстура проверена `hostapd_cli status` (state=ENABLED, freq=2432).

## Ровно одна попытка

```
uptime 659.58  -> baseline, sampler открыт, scan прошёл
uptime 703.78  -> /run/wo_open M6TEST 2432 be:72:be:fb:e8:a9
send=68 ifindex=2 ssid=M6TEST freq=2432
ACK err=0 (ok)
uptime 708.91  -> slsi_rx_connect_ind: Connect failed. FAPI code:32780
uptime 713.87  -> конец окна
```

Задержка CONNECT → отказ **5.1 с**. Это не мгновенный отказ, а таймаут внутри попытки.

## FAPI за окно (1288 записей)

```
TX 0x2005 MLME_ADD_SCAN_REQ   (n=6)
RX 0x2105 ADD_SCAN_CFM
RX 0x2300 MLME_SCAN_IND  x7
```
**Ни `0x200b CONNECT_REQ`, ни `0x210b CONNECT_CFM`.** Единственная TX-запись за весь прогон —
скан.

## AP

`hostapd_cli all_sta` — пусто, `ap.log` пуст. Ни auth, ни assoc.

## Вывод

С BSSID драйвер **не отправляет** `MLME_CONNECT_REQ` в прошивку, но через 5.1 с сам генерирует
`CONNECT_IND` с `0x800C`. Значит:

- это не отказ прошивки на join — запроса не было;
- `0x800C` в этом случае — **синтетический таймаут** драйвера (ожидание процедуры, которая
  не начиналась), а не ответ AP и не результат ассоциации;
- узел отказа — между `cfg80211_connect` и `fapi_send` в `slsi_wlan_connect`.

Совместимо с round8 §1: при переданном BSSID драйвер допускает `sta_bss == NULL` и идёт дальше
с заданным BSSID/каналом; в нашей сборке эта ветка не доходит до FAPI.

## Где смотреть дальше

1. `slsi_wlan_connect` в локальном дереве: что стоит между `cfg80211_get_bss` и
   `slsi_mlme_connect` (ADD_VIF, action frames, UAPSD boost) и что возвращает `-EINVAL`/ждёт.
2. Отдельно: почему `rx.c:1394+` превращает отсутствие процедуры в `0x800C` через 5 с —
   найти таймер.
3. Проверить, не мешает ли незавершённый предыдущий CONNECT: в dmesg были отказы в
   128/149/171/546 с, наша попытка — 708.

## Исправлено в наблюдении

Порядок sampler — открыть и удержать, затем скан — даёт 1288 записей вместо 1.
