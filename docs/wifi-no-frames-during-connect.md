# Все probe request от M6 — от скана; в окне CONNECT в эфир не уходит ничего

> **Qualification/correction (2026-12-02):** the causal and no-air/PHY-defect
> conclusions below are not established. The scan-only census used an unsupported
> `dmesg -C` and did not isolate a fresh log; AP absence lacks a matched clock
> window/positive control. Current AP BSSID/interface state also disagrees.
> Preserve raw counts as historical, not as excluded hypotheses. See
> [the reboot audit](approved-ram-reboot-20261202.md).

Boot `9007a937-...`. AP `M6TEST`, `hostapd -d`, лог драйвера с каждым принятым mgmt-кадром.
Разметка окна по `uptime`:

```
1133.23  SCAN_START
1175.44  SCAN_END      (42 с — полный скан, ожидаемо)
1180.71  CONNECT       (через 5.3 с после скана)
1190.97  END
```

Итог по кадрам от `40:ed:98:11:11:57` за всё окно:

```
5 × stype=4 (WLAN_FC_STYPE_PROBE_REQ)
0 × AUTH
0 × ASSOC_REQ
0 × DEAUTH
```

## Вывод

Все 5 probe request приходятся на скан. **В окне CONNECT (1180.7-1190.9) в эфир не уходит ни
одного кадра вообще.** Ни probe, ни auth.

То есть прошивка получает `MLME_CONNECT_REQ`, отвечает `CONNECT_CFM`, и дальше:

- не сканирует,
- не шлёт auth,
- через 5.05 с отдаёт `CONNECT_IND 0x800C`,
- драйвер удаляет VIF (`0x2008`).

## Что это локализует

Отказ происходит **целиком внутри MCU**: до любого эфирного кадра. Не AP, не канал, не антенна,
не TX-тракт (они доказанно работают — 5 probe request приняты с уровнем −12 dBm), не драйвер,
не FAPI-транспорт.

Единственное, чего не хватает для начала join, — локальное состояние прошивки, которое
в RAM-режиме не задано. Кандидаты (не проверены):

1. Запись в SCSC MIB/`wlan.hcf`, которую stock-стек выставляет до CONNECT (например,
   SSID/security profile или параметры pre-join scan).
2. Пропущенная процедура `slsi_mlme_add_scan` с `FAPI_SCANTYPE_CONNECT` — в нашем случае
   CONNECT шёл напрямую, без connect-scan (мы дали BSSID, ветка `sta_bss == NULL`
   в `cfg80211_ops.c:898`).
3. Отсутствие `MLME_SET_REQ`-полей, которые в stock приходят от framework через MIB.

## Следующий шаг (без перезагрузки)

Включить обратно `sample_int` и посмотреть в FAPI окне CONNECT, идёт ли вообще какая-либо
активность MCU между CFM и IND. Если MCU молчит 5 с — это внутренний таймер прошивки.
