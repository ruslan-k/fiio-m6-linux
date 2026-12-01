# ПРОРЫВ: BSS реально попадают в cfg80211 — 5 точек за один скан

Boot `14e37346`. Я не монтировал debugfs раньше — после `mount -t debugfs none /sys/kernel/debug`
в этом ядре **есть tracepoints cfg80211**, включая `rdev_scan`, `cfg80211_inform_bss_width_frame`,
`cfg80211_scan_done`.

Трасса одного `TRIGGER_SCAN`:

```
wscan_full  rdev_scan: phy0
wscan_full  rdev_return_int: phy0, returned: 0
kworker/u4:0  cfg80211_inform_bss_width_frame: phy0, band: 0, freq: 2432 signal: -3700
kworker/u4:0  cfg80211_inform_bss_width_frame: phy0, band: 0, freq: 2412 signal: -4300
kworker/u4:0  cfg80211_inform_bss_width_frame: phy0, band: 0, freq: 2462 signal: -5600
kworker/u4:0  cfg80211_inform_bss_width_frame: phy0, band: 0, freq: 2462 signal: -6000
kworker/u4:0  cfg80211_inform_bss_width_frame: phy0, band: 0, freq: 2457 signal: -6300
kworker/u4:0  cfg80211_scan_done: aborted: false
```

## Что это меняет

Ядро **принимает пять BSS** и корректно завершает скан. Значит:

- `slsi_find_scan_channel()` не возвращает NULL — моя прошлая гипотеза опровергнута;
- драйвер не теряет `MLME_SCAN_IND`, не путает `scan_id`, каналы в порядке;
- сканирование радио работает полностью.

Остаётся последнее звено: **`GET_SCAN` отдаёт 0 BSS**, хотя они в кэше cfg80211. Это уже
netlink-слой выдачи, а не радио.

## Что проверено по GET_SCAN

- `GET_SCAN` = 32 (сверено с заголовком), `IFINDEX`=3, `WDEV`=153, `BSS`=47.
- Варианты запроса: только `IFINDEX`, без атрибутов (`NLM_F_DUMP`) — оба `DONE, bss=0 msgs=0`.
- То есть dump завершается пустым **без единого BSS-сообщения**, хотя `inform_bss` был вызван.

Гипотеза-фаворит: BSS привязаны к `wdev`, который уже не тот (наш `wlan0` переоткрывался
`ifconfig down/up` несколько раз, `wdev` мог быть пересоздан), или dump фильтрет по
`wdev->iftype` и не находит активного STA.

## Next: трасса на стороне выдачи

Включить `cfg80211_get_bss` и посмотреть, вызывается ли он при `GET_SCAN`, и с какими
параметрами (wdev/iftype). Если не вызывается — фильтр отсекает до него; если вызывается
с результатом 0 — искать в `nl80211_dump_scan` условие по `wdev->current_bss`.
