# CONNECT исправлен: ядро больше не падает, прошивка возвращает `HOST_REQUEST_FAILED`

Boot `bbc1f1ad`. Консультант в round5 был прав, я — нет.

## Исправление

Мой предыдущий отчёт (`wifi-connect-kernel-null-deref.md`) называл причиной Oops
`rsse_len == 0`. Это неверно. Реальная строка — `mlme.c:2331`:

```c
fapi_set_u16(req, u.mlme_connect_req.channel_frequency, (2 * channel->center_freq));
```

`channel` заполняется **только** из `NL80211_ATTR_WIPHY_FREQ` (`nl80211.c:7890`). Без атрибута
он NULL, а `center_freq` — первое поле `struct ieee80211_channel`, отсюда адрес `0x4`.
Пересборка ядра не нужна: ошибка была в моём netlink-запросе.

## Проверка на чистой загрузке

`wconnect4` с полным набором: `IFINDEX`, `SSID`, `MAC`(bssid), `WIPHY_FREQ=2432`,
`AUTH_TYPE=OPEN_SYSTEM`, `PRIVACY`, `WPA_VERSIONS=2`, `CIPHER_SUITES_PAIRWISE=CCMP`,
`CIPHER_SUITE_GROUP=CCMP`, `AKM_SUITES=PSK`, `IE`=RSN(WPA2-PSK/CCMP).

```
send=132 psk_len=16 freq=2432
ACK err=0 (ok)
RC=0
```

```none
dmesg: Unable to handle / Internal error  ->  0
wlan0: - slsi_rx_connect_ind: Connect failed. FAPI code:32780
```

`0x800C = FAPI_RESULTCODE_HOST_REQUEST_FAILED`.

## Что это значит

1. **Ядро стабильно.** Запрос дошёл до прошивки и вернулся `CONNECT_IND`; Oops нет,
   `genl_lock` не залип, SSH-сессия жива.
2. Прошивка отклонила конкретный запрос, а не сломалась. До результата обе стороны согласны
   в ABI — это тот самый шаг, которого не хватало.
3. `HOST_REQUEST_FAILED` — общий код, а не точная причина. Возможные: RSN IE не совпал с тем,
   что реально вещает AP (или AP ждёт то, чего в IE нет), неверный `capability` из-за
   отсутствия `PRIVACY`-флага в кадре, либо прошивка ждёт полного supplicant-цикла
   (4-way handshake делает не она).

## Следующий шаг

Сравнить наш RSN IE с реальным beacon/probe-response AP `FC:34:97:8B:0A:C0`
(pairwise/group/AKM/capabilities) — по трассе `cfg80211_inform_bss_width_frame` видно частоту,
но не IE. IE придётся достать из `NL80211_ATTR_IE` в `GET_SCAN` в окне кэша.

## Откат

`nl80211_CMD_DISCONNECT`, при необходимости один `down/up`. Никаких изменений ядра.
