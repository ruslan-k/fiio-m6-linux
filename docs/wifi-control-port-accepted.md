# Control-port принят (`ACK err=0`) — прошлый `-34` был моим багом в атрибуте

Boot `bbc1f1ad`. Исправленная проба `wconnect6`.

## Что было неверно

`NL80211_ATTR_CONTROL_PORT` — `NLA_FLAG`, payload пустой. Я слал `u32 0x888e` в payload, ядро
ответило `-34` (`ERANGE`, не `EOPNOTSUPP`), и я записал это как «драйвер не поддерживает».

## Замер

```
send=136 psk_len=16 freq=2432
ACK err=0 (ok)
```

Ядро приняло CONNECT с control-port. После него:
```
slsi_rx_connect_ind: Connect failed. FAPI code:32780
```
тот же `0x800C`.

## Вывод

Control-port **не был** причиной отказа и не был неподдержан. §1 и §2 из
`docs/wifi-corrections-round7.md` подтверждены замером.

Строка `WIPHY_FLAG_CONTROL_PORT_PROTOCOL` в `cfg80211_ops.c:3022-3025` соответствует поведению.

## Где мы

Все известные «магические» атрибуты CONNECT теперь перепробованы и рабочие:
`IFINDEX`, `MAC`, `IE` (RSN), `SSID`, `AUTH=OPEN`, `PRIVACY`, `CIPHER_P/G`, `WPA_VERS`, `AKM`,
`WIPHY_FREQ`, `CONTROL_PORT`. ACK везде 0, ответ прошивки неизменно `0x800C`.

Дальше по round7: не перебирать атрибуты, а смотреть эфир на изолированном AP (E1) — уходит ли
auth/assoc и что отвечает точка доступа.
