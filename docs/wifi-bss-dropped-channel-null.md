# Причина найдена по исходнику: `slsi_find_scan_channel()` возвращает NULL -> BSS отбрасывается

`rx.c:110` (`slsi_rx_scan_pass_to_cfg80211`):

```c
u16 freq = SLSI_FREQ_FW_TO_HOST(fapi_get_u16(skb, u.mlme_scan_ind.channel_frequency));
struct ieee80211_channel *channel = slsi_find_scan_channel(sdev, mgmt, mgmt_len, freq);
...
if (channel) { bss = cfg80211_inform_bss_frame(...); }   /* else: молча ничего */
```

`slsi_find_scan_channel()` (`rx.c:24`) берёт канал из IE:
```c
if (scan_ds)      chan = scan_ds[2];        /* WLAN_EID_DS_PARAMS */
else if (scan_ht) chan = scan_ht[2];        /* WLAN_EID_HT_OPERATION */
if (chan) freq = ieee80211_channel_to_frequency(chan, band);
if (!freq) return NULL;
return ieee80211_get_channel(sdev->wiphy, freq);
```

И `mlme.h:20`: `#define SLSI_FREQ_FW_TO_HOST(f) ((f) / 2)`.

## Гипотеза (единственная, объясняющая всё наблюдённое)

Probe response от прошивки 2018 года не содержит `DS_PARAMS`/`HT_OPERATION` IE, или содержит
их, но `channel_frequency` приходит в единицах, отличных от MHz→/2, — тогда либо `freq`
получается невалидным (как `65544` из моего ручного дампа WIPHY_BANDS), либо
`ieee80211_channel_to_frequency` даёт частоту, которой нет в таблице wiphy, и
`ieee80211_get_channel()` возвращает NULL.

Проверка на стоке говорит в пользу первой части: **в рабочем Android те же кадры дают
BSS** — но сток использует тот же драйвер, значит дело не в формате IE, а в состоянии
`wiphy`/каналов на момент вызова. Разница между Android и нами — момент запуска сервиса.

## Доказательство, которое нужно

Один scan с `SLSI_MLME` на DBG4 (`slsi_dbg_lvl_all=9` уже даёт DBG1..DBG3) и чтение
`freq:%d` из `slsi_rx_scan_pass_to_cfg80211` — эта строка печатает **до** вызова
`ieee80211_get_channel`, то есть прямо показывает, какая частота не находится.

Лимит: `SLSI_NET_DBG4` может быть не скомпилирован (как DBG3 в стоковом `#102`).
В этом случае единственный способ — поднять `slsi_dbg_lvl_compat_all` и проверить, не
печатает ли DBG4 через `dev_info` этого ядра.

## Если соблюдено — что это меняет

Если частота не находится в `wiphy`, то это **не ошибка прошивки и не регдомен**, а
следствие того, что `slsi_cfg80211_update_wiphy` зарегистрировал каналы под другой
номер/band, чем тот, который выбирает `ieee80211_channel_to_frequency`. Такое возможно,
если в `sdev->wiphy->bands[2GHZ]` каналы идут с `hw_value`, отличным от номера канала.

## Next

1. Читать `slsi_cfg80211_update_wiphy` (`cfg80211.c`) — как заполняются `hw_value`/`center_freq`.
2. Сравнить с `ieee80211_channel_to_frequency(chan, IEEE80211_BAND_2GHZ)` для chan=1..13.
3. Если расхождение подтвердится — точечный фикс: передавать частоту в MHz напрямую, не через /2.
