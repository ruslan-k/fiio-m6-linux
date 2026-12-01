# EAPOL умеет ходить через netdev — у драйвера есть отдельная очередь для него

Boot `bbc1f1ad`. Проверено по коду, что 4-way в userspace реализуем не через control-port,
а обычным пакетом через `wlan0`.

## Передача (TX)

`netif.c:479-484` — `slsi_netif_get_queue()`:
```c
case ETH_P_PAE:            /* 0x888E */
case ETH_P_WAI:
        SLSI_NET_DBG3(dev, SLSI_TX, "EAP packet. Priority Queue Selected\n");
        return SLSI_NETIF_Q_PRIORITY;
```

`tx.c:137-140`:
```c
case ETH_P_PAE:
case ETH_P_WAI:
        return slsi_tx_eapol(sdev, dev, skb);
```

`tx.c:41-44` — драйвер даже разбирает M4 в EAPOL-Key, то есть эта линия использовалась живьём.

## Приём (RX)

`rx.c:1310+` в ветке успеха разбирает `peer->assoc_ie`, `wmm`, `tspec` — но EAPOL в userspace
отдаётся обычным RX-путём netdev (для этого и нужна очередь приоритета на TX).

## Вывод

Хост может:
1. отправить `CONNECT` (как сейчас);
2. в ответ на `EAPOL-Key M1` от AP принять кадр на `wlan0` (`AF_PACKET`, `ETH_P_PAE`);
3. ответить `M2`, получить `M3`, поставить ключи через `NL80211_CMD_NEW_KEY`
   (`.add_key` реализован, `slsi_mlme_set_key` вызывается);
4. отправить `M4` и ждать `CONNECT_IND`.

`NL80211_ATTR_CONTROL_PORT` при этом не нужен: `-EOPNOTSUPP` только на атрибут, а не на сам трафик.

## Что это стоит

Минимальный EAPOL-supplicant: парсинг EAPOL-Key (без RSN IE negotiation — она уже в CONNECT),
`PRF-512` для PTK, алгоритм CCMP key-hierarchy, `NEW_KEY` для PTK/GTK. Порядок — несколько сотен
строк C, а не тысячи: WPA2-PSK c CCMP, единственный AKM.

## Но сначала надо подтвердить предпосылку

Пункт «прошивка ждёт host EAPOL» пока опирается на форму `MLME_CONNECT_IND` и на то, что в
`mlme.c:2328` нет ключей. Это гипотеза, не факт из документации прошивки.
Проверить дёшево: слушать `wlan0` на `ETH_P_PAE` во время CONNECT и посмотреть, приходит ли
`EAPOL-Key M1` от AP. Если приходит — цикл нужен; если нет — прошивка даже не дошла до 4-way,
и причина раньше (association).
