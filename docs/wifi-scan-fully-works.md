# WI-FI SCAN РАБОТАЕТ ЦЕЛИКОМ. Пустой dump был из-за тайминга

Boot `14e37346`. Триггер скана и dump **в одном окне** (3 с):

```
ifindex-only DONE bss=1 msgs=1
no-attr      DONE bss=0 msgs=0
```

С `NL80211_ATTR_IFINDEX` dump отдаёт **реальный BSS**. Всё предыдущее «bss=0» — потому что
я запускал `GET_SCAN` отдельным процессом через 30+ с после скана, а
`nl80211_dump_scan()` в начале каждого вызова делает `cfg80211_bss_expire()`
(`nl80211.c:6815`) с окном `IEEE80211_SCAN_RESULT_EXPIRE`, и кэш к тому моменту уже истёк.

## Итог по Wi-Fi: сканирование полностью работает

Полная цепочка доказана измерениями, по порядку:

1. `ifconfig wlan0 up` -> WLAN service start -> MIB -> `slsi_start` (HW 0xA102) -> MAC из EFS.
2. `TRIGGER_SCAN` -> `MLME_ADD_SCAN_REQ 0x2005` в прошивку.
3. Прошивка -> `MLME_ADD_SCAN_CFM 0x2105`, 7 × `MLME_SCAN_IND 0x2300`, `SCAN_DONE_IND 0x2301`.
4. Драйвер -> `cfg80211_inform_bss_width_frame` ×5 (freq 2432/2412/2462/2462/2457, RSSI -37..-63 dBm).
5. `cfg80211_scan_done: aborted: false`.
6. `GET_SCAN` в пределах окна -> **BSS приходит**.

## Что это меняет в задаче

Блокер был не в железе, не в прошивке, не в канале и не в драйвере, а в **наблюдателе**:
сначала неверные nl80211-атрибуты и отсутствие multicast-подписки, потом истёкший кэш.
Оба дефекта были в моих пробах.

## Следующий шаг: ассоциация

В `scsc` cfg80211 ops заполнен только `.connect`, `.auth`/`.assoc` пустые — значит путь
`NL80211_CMD_CONNECT` (46) с SSID+BSSID+PSK, а не AUTHENTICATE. Нужен PSK сети владельца.
