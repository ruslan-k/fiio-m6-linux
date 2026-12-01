# `MLME_CONNECT_REQ/CFM` проходят. Отказ — на уровне ассоциации/ключа

Boot `bbc1f1ad`. Трасса hip4 sampler вокруг одного CONNECT (RSN IE согласован с AP):

```
n=6    p1=0x20 CTRLTX  .. 0x2007   (ADD_VIF)
n=81   p1=0x21 CTRLRX  .. 0x2107
n=93   TX 0x200f  /  n=133 RX 0x210f
n=145  TX 0x2002  /  n=165 RX 0x2102
n=182  TX 0x200b  /  n=272 RX 0x210b     <-- MLME_CONNECT_REQ / MLME_CONNECT_CFM
```

`CONNECT_REQ` ушёл в прошивку, `CONNECT_CFM` вернулся, ядро не падает.
`slsi_rx_connect_ind: Connect failed. FAPI code:32780` (`0x800C HOST_REQUEST_FAILED`) —
результат собственно попытки соединения, а не отказ в приёме запроса.

## IE AP `hellyeah` (`FC:34:97:8B:0A:C0`, ch5), прочитан с устройства

```
RSN: 01 00 | group 000fac04 | pairwise 1 x 000fac04 | AKM 1 x 000fac02 | caps 0x000c
```
Наш запрос: те же group/pairwise/AKM; capabilities приведены к `0x000c`.
**IE совпадает полностью** — отказ не из-за несовпадения RSN.

## Где мы сейчас

- Ядро: не падает (WIPHY_FREQ обязателен).
- Прошивка: принимает `CONNECT_REQ`, отвечает `CONNECT_CFM`.
- Ассоциация: `HOST_REQUEST_FAILED` при летящем запросе — то есть прошивка не смогла
  выполнить сам join (не нашла/не приняла ключ, или AP вернул отказ в 4-way).

## Дальше

Нужен один из двух путей:
1. Штатный vendor `wpa_supplicant -Dnl80211` v2.6 (`/opt/m6-wpa`) под UID1010 — он делает
   4-way handshake, который наш сырой CONNECT не делает вовсе. Owner-password уже в `/run`.
2. Если и supplicant упрётся в `0x800C` — смотреть, какой именно шаг прошивки вернул этот код
   (ASSOC_REQ ушёл? пришёл ли сигнал с AP?).

## Откат

`NL80211_CMD_DISCONNECT` / `down/up`. Ядро не менялось, разделы не тронуты.
