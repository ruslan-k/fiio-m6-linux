# Отзыв трёх моих утверждений (по разбору round7)

Три вывода из моих прошлых отчётов неверны. Проверено по коду, не по выводам пробника.

## 1. `ACK err=-34` — это ERANGE, а не «EOPNOTSUPP»

В `wifi-control-port-unsupported.md` я написал `-EOPNOTSUPP` для отрицательного ACK на
`NL80211_ATTR_CONTROL_PORT`. По `errno.h`: `ERANGE = 34`, `EOPNOTSUPP = 95`. Значит либо запрос
был сформирован неверно (я положил pu16 `0x888e` в payload флага), либо отказ другой природы.

По `nl80211.c` `NL80211_ATTR_CONTROL_PORT` — **`NLA_FLAG`**, payload должен быть пустым
(`nla_len = 4` с заголовком). EtherType передаётся отдельным атрибутом
`NL80211_ATTR_CONTROL_PORT_ETHERTYPE` как native `u16`, по умолчанию `ETH_P_PAE`.

Вывод «драйвер не поддерживает control-port» **не доказан**. Более того,
`cfg80211_ops.c:3022-3025` выставляет `WIPHY_FLAG_CONTROL_PORT_PROTOCOL`.

## 2. `e_type=3` — это ET_DYN, а не ET_EXEC

В том же отчёте я назвал вендорный `wpa_supplicant` ET_EXEC по `e_type=3`. На деле `ET_EXEC = 2`,
`ET_DYN = 3`. Первые 18 байт не дают ни interpreter, ни ABI — нужны `readelf -h -l -d`,
реальные `PT_INTERP`/`DT_NEEDED`.

## 3. «Прошивка не передала ни одного кадра» — сильнее, чем доказано

`PKT_TX = 0` в сэмплере и ноль EAPOL на `AF_PACKET` не доказывают, что в эфире не было
`ASSOC_REQ`. Сэмплер покрывает не все кадры, а «ноль на сокете» может означать тайминг, дроп или
отсутствие peer. Это остаётся **сильной подсказкой**, но не доказательством.

## Что из этого следует

Round7 прав в главном: у прошивки association делает firmware, а не хост —
`rx.c:1561-1627` вызывает `slsi_peer_update_assoc_req(sdev, dev, peer, skb)` с **пришедшим из
прошивки** skb. Мой вывод «нужен host-built assoc, поэтому нужен supplicant» опирался на неверное
чтение: в `CONNECT_REQ` действительно нет ключей, но assoc_ie берётся из indication, а не от хоста.

Правильный приоритет: сначала **join evidence** (уходит ли auth/assoc, и что отвечает AP), потом
криптография. EAPOL-движок писать пока незачем.

## Следующий шаг

1. Исправить control-port пробу: `NLA_FLAG` без payload.
2. Собрать нативный wpa_supplicant (hostap) под musl/AArch64 из RAM-образа — round7 §5 — вместо
   возни с bionic-бинарником.
3. Для join evidence — изолированный открытый AP (round7 E1), а не основная сеть.
