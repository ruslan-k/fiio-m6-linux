# Oops исправлен: `WIPHY_FREQ` был причиной. Прошивка отвечает `HOST_REQUEST_FAILED`

Boot `bbc1f1ad` (чистая RAM-загрузка). Консультант в round5 был прав, мой прежний разбор — нет.

## Причина Oops

`mlme.c:2331`:
```c
fapi_set_u16(req, u.mlme_connect_req.channel_frequency, (2 * channel->center_freq));
```
`channel` заполняется только из `NL80211_ATTR_WIPHY_FREQ` (`nl80211.c:7890`). Без атрибута он
NULL; `center_freq` — первое поле `struct ieee80211_channel`, отсюда адрес падения `0x4`.
Моя прошлая версия про `rsse_len == 0` неверна: до строки 2311 дело не доходило.

**Пересборка ядра не нужна.** Ошибка была в netlink-запросе.

## Результат полного CONNECT

Атрибуты: `IFINDEX`, `SSID`, `MAC`=bssid, `WIPHY_FREQ=2432`, `AUTH_TYPE=OPEN_SYSTEM`,
`PRIVACY`, `WPA_VERSIONS=2`, `CIPHER_SUITES_PAIRWISE=CCMP`, `CIPHER_SUITE_GROUP=CCMP`,
`AKM_SUITES=PSK`, `IE`=RSN(WPA2-PSK/CCMP).

```
send=132 psk_len=16 freq=2432
ACK err=0 (ok)
RC=0
```
```
dmesg: Unable to handle / Internal error   ->  0
wlan0: - slsi_rx_connect_ind: Connect failed. FAPI code:32780
```
`0x800C = FAPI_RESULTCODE_HOST_REQUEST_FAILED` (`fapi.h:425`).

## Что это доказывает

1. Ядро стабильно: запрос дошёл до прошивки, пришёл `CONNECT_IND`, `genl_lock` не залип,
   SSH-сессия жива. Цикл проверки теперь дешёвый — без перезагрузки.
2. Прошивка отклонила конкретный запрос (`HOST_REQUEST_FAILED`), а не сломалась.
   ABI обеих сторон согласован — этого шага не хватало всё время.

## IE AP прочитать пока не удалось

`GET_SCAN` в окне кэша вернул ровно один BSS:
```
BSSID: f4:0d:9f:eb:4f:38   IE: 000a 506176656c486f757365 ("PavelHouse")
```
Это соседний AP (`PavelHouse`, ch1), не `hellyeah`. То есть наш AP не попал в кэш за окно
~4 с. Частота 2432 не подтверждена из IE — она из ранней трассы `inform_bss_width_frame`.

## Следующий шаг

Достать IE именно `FC:34:97:8B:0A:C0`: скан в окно, `GET_SCAN` в пределах 3-4 с, фильтр по BSSID.
Сравнить с нашим RSN IE (`30 14 01 00 00 0f ac 04 01 00 00 0f ac 04 01 00 00 0f ac 02 00 00`)
по pairwise/group/AKM/capabilities.

## Откат

`NL80211_CMD_DISCONNECT`; при необходимости один `down/up`. Ядро не менялось.
