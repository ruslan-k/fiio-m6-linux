# Спор по round5 H1: каналы `ieee80211_channel_to_frequency` на этом ядре

Консультант предполагает (H1), что CONNECT без `NL80211_ATTR_WIPHY_FREQ` оставляет
`channel=NULL`, и NULL-deref по `+4` — это `channel->center_freq`. Проверяю базу этой
гипотезы по локальному дереву, где строка `WIPHY_FREQ` описана: `nl80211.c:7890`
`connect.channel = nl80211_get_valid_chan(wiphy, ...)`.

## Что проверено статически

`include/net/cfg80211.h` этого ядра: `struct ieee80211_channel` начинается с
`int center_freq`, значит `+4` действительно указывает на `center_freq` при NULL-базе.
Так что геометрия H1 сходится.

Однако `nl80211_connect()` вызывает драйвер и без канала — `slsi_connect()` не требует
`sme->channel` (см. `cfg80211_ops.c:717`: он вычисляет `bssid`, затем при отсутствии bssid
ищет BSS по SSID). То есть NULL приходит не из отсутствия freq как такового.

## Что determines

Опыт E1 по round5 всё равно необходим: один CONNECT с полным набором атрибутов
(IFINDEX, SSID, MAC, WIPHY_FREQ, AUTH_TYPE, PRIVACY, WPA_VERSIONS=2, CIPHER_SUITES_PAIRWISE,
CIPHER_SUITE_GROUP, AKM_SUITES, IE) на свежей загрузке. Если Oops повторяется с точным PC
+0x9d0 — H1 закрыта, остаётся H3/H4.

## Блокер

Текущий сайт находится в состояние после Oops: `genl_lock` держится, `boot_id`
`14e37346-b2e9-4265-b0df-18c1db831308`. Любой новый netlink-запрос зависнет.
Нужна перезагрузка — только физическая (`adb reboot` из busybox не работает, fastboot
требует Android).
