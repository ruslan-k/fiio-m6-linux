# Kernel NULL-deref in `slsi_mlme_connect()` при попытке ассоциации

Boot `14e37346`. NetworkManager хоста хранит тот же пароль для `hellyeah` и `hellyeah_5G`
(подтверждено владельцем), PSK доставлен на устройство через SSH stdin в `/run/psk.txt`
(mode 600, tmpfs, в репозиторий не попадает).

## Что сработало
`NL80211_CMD_CONNECT` доходит до драйвера и `slsi_connect()` вызывается:
```
OOM rdev_connect: phy0, netdev:wlan0(2), bssid: fc:34:97:8b:0a:c0,
                   ssid: hellyeah, auth type: 0, privacy: false, wpa versions: 1
```

Две попытки, оба раза драйвер отверг запрос **до** отправки в прошивку:

1. Без `NL80211_ATTR_IE`:
```
slsi_mlme_connect_build_rsse: crypto.wpa_versions(1) but no rsn/wpa ie
slsi_mlme_connect: ERROR preparing RSSE
slsi_connect: connect failed: -22
```
Это моя ошибка заполнения: я выставил `NL80211_ATTR_WPA_VERSIONS=1`, но не приложил RSN IE.
Драйвер (`mlme.c:2004-2019`) при `wpa_versions != 0` обязательно ищет RSN/WPA IE в `sme->ie`.

2. С `NL80211_ATTR_IE` (RSN: WPA2-PSK, CCMP) и `NL80211_ATTR_PRIVACY`:
```
Unable to handle kernel NULL pointer dereference at virtual address 00000004
Internal error: Oops - BUG: 96000005 [#1] PREEMPT SMP
PC is at slsi_mlme_connect+0x9d0/0xeb8
```
После этого `genl_lock` остаётся взятым: все последующие `wconnect` и `ifconfig` висят в
`D`-состоянии (`wchan=genl_lock` / `rtnl_lock`). То есть **одна попытка CONNECT ломает
nl80211 для всей системы до перезагрузки**.

## Где именно падает

`mlme.c:2310`:
```c
if (sme->ie_len) {
    r = slsi_mlme_connect_info_elements(sdev, dev, sme);
    if (r) return r;
    rsse_len = slsi_mlme_connect_build_rsse(sme, &rsse, &mfp);   /* вернул 0 */
    if (rsse_len < 0) return rsse_len;                            /* 0 < 0 ложно — ошибка НЕ поймана */
}
```
`slsi_mlme_connect_build_rsse()` возвращает `0`, когда не нашёл IE (строки 1999-2000 и 2016-2019),
но код трактует возврат как длину и проверяет только `< 0`. При нулевой длине дальше идёт
`fapi_alloc(... 2 + rsse_len ...)` с пустым RSSE, и `slsi_mlme_connect` разыменовывает
`x0 = 0` (смещение `+4` — первое поле структуры, в которую пишет `mfp`).

## Что это значит для починки

Это **баг драйвера этого ядра**, а не моей пробы и не прошивки. При `sme->ie_len != 0`
и валидном RSN IE прошивка ещё до `MLME_CONNECT_REQ` падает в ядре. Варианты, все
требуют правки образа, а не только netlink-запроса:

- D1. Подать CONNECT **без** `NL80211_ATTR_IE`, но и без `WPA_VERSIONS` — тогда
  `sme->crypto.wpa_versions == 0`, и `build_rsse` уходит в ветку `osen_ie`, возвращает 0
  по `if (!osen_ie) return 0;` (`mlme.c:1999`). Та же ловушка, тот же NULL.
- D2. Обойти драйвер: `wpa_supplicant -Dnl80211` тоже вызовет CONNECT — тот же путь, тот же краш.
- D3. Заполнять RSSE вручную через vendor-команду драйвера, минуя `slsi_connect` — требует
  разбора vendor API.
- D4. Патч драйвера (правка `if (rsse_len < 0)` -> `if (rsse_len <= 0)` для RSN-ветки) и
  пересборка ядра. Прямо запрещено правилами проекта.

## Решение владельца требуется

Правило «no kernel rebuild» блокирует единственный надёжный путь. Нужно либо разрешение
на пересборку ядра с этим однострочным фиксом, либо согласие, что Wi-Fi остаётся на уровне
«сканирует, но не ассоциируется» в этой сборке.

## Как воспроизвести

```sh
/run/wconnect2 /run/psk.txt hellyeah FC:34:97:8B:0A:C0   # новый запрос уйдёт в D-state
dmesg | grep -E 'NULL pointer|slsi_mlme_connect'
```
После этого до перезагрузки nl80211 заблокирован.
