# Wi-Fi: наблюдатель был дефектным. Скан ЗАВЕРШАЕТСЯ штатно, но с нулём BSS

Boot `14e37346`. План консультанта `plans/2026-12-02-wifi-association.md` (commit `f002d54`)
указал на дефект моего пробника — и это подтвердилось на устройстве.

## Дефект пробника
В `diag/btstack-scsc/wscan_nl.c` атрибуты заданы по памяти: `SCAN_SSIDS=7`,
`SCAN_FREQUENCIES=118`. Проверено по `include/uapi/linux/nl80211.h` этого ядра:

```
NL80211_ATTR_KEY_DATA           = 7      <- мой "SCAN_SSIDS"
NL80211_ATTR_SCAN_FREQUENCIES   = 44
NL80211_ATTR_SCAN_SSIDS         = 45
NL80211_ATTR_WIPHY_BANDS        = 22
NL80211_ATTR_BSS                = 47
```

Плюс не подписывался multicast-группа `scan`, поэтому события завершения не приходили, а
`recv()` висел вечно. Все прошлые выводы «скан висит» — артефакт наблюдателя.

## Исправленный пробник (wscan_full.c)
`CTRL_CMD_GETFAMILY` по имени -> `NL80211_MCGRP_SCAN` id -> `NETLINK_ADD_MEMBERSHIP` -> trigger.

```
scan group id=3
nl80211 family id=19
joined scan group
trigger send=36
EVT TRIGGER_SCAN cmd=33 seq=0 len=164
ACK seq=4001 err=0
EVT NEW_SCAN_RESULTS cmd=34 seq=0 len=164
total events=2
```

Скан **запускается и корректно завершается** (`NEW_SCAN_RESULTS`). Дерево:
`include/uapi/linux/nl80211.h` в этом дереве имеет `NL80211_ATTR_SCAN_SSIDS` до 45 —
то есть это ядро новее, чем заголовок cfg80211, который я предположил, и мои past-выводы о
"старом ядре" относились к ядру, а не к nl80211-поверхности.

## Скан завершается с нулём BSS
`GET_SCAN` сразу после завершения: `DONE after 0 msgs, bss=0`. То есть cfg80211 получил
scan-done без единого BSS. Это ровно гипотеза H2 плана (`CFM SUCCESS и DONE без scan IND`) —
и она теперь не гипотеза, а измерение.

Дальше по плану: HIP4 sampler для проверки, пришёл ли `MLME_SCAN_IND`/`ADD_SCAN_CFM` с
`result_code`, и если да — где теряется BSS (rx.c `cfg80211_inform_bss_frame`).

## Замечание по установке связи
План отдельно предупреждает: обычный scan работает без firmware STA VIF, и `.auth/.assoc`
в cfg80211 ops не заполнены — только `.connect`. Значит путь ассоциации — `NL80211_CMD_CONNECT`
с SSID+BSSID+PSK, а не AUTHENTICATE.
