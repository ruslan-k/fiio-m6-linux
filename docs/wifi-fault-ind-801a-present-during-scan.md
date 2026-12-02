# `FAULT_IND 0x801A` идёт и от скана: не CONNECT-специфичен, но и не «шум»

> **Qualification/correction (2026-12-02):** the causal and no-air/PHY-defect
> conclusions below are not established. The scan-only census used an unsupported
> `dmesg -C` and did not isolate a fresh log; AP absence lacks a matched clock
> window/positive control. Current AP BSSID/interface state also disagrees.
> Preserve raw counts as historical, not as excluded hypotheses. See
> [the reboot audit](approved-ram-reboot-20261202.md).

Boot `9007a937-...`. AP `M6TEST`.

## Наблюдение

После одиночного CONNECT:
```
FAULT_IND: |cpu PHY|id 0x801A|arg 0x00000002|count 1|timestamp  839318616
slsi_rx_connect_ind: Connect failed. FAPI code:32780
```

Прогон **только скана**, без CONNECT:
```
scan_only_faults=18
```
18 `FAULT_IND 0x801A` за один скан, ни одного CONNECT.

## Вывод

`0x801A` — не следствие CONNECT. Это постоянный PHY-фолт, который прошивка репортит при любой
RF-активности (скан тоже передаёт и принимает).

Значит `0x801A` — реальный дефект PHY-уровня, но не единственная причина отказа: скан при этом
работает, BSS находятся, probe request уходят и принимаются.

## Что это меняет в картине

Ранее (в ранних отчётах) `0x801A` был записан как «пост-ассоциационный шум» и отозван владельцем
как признак дефекта юнита. Сейчас видно иное: он присутствует всегда при RF-работе, включая
успешный скан.

Это **согласуется** с тем, что скан проходит, а CONNECT нет: PHY работает частично (RX/TX для
scan/probe), но какая-то часть PHY-состояния не в порядке, и MLME-процедура assoc на неё
опирается.

## Ограничение

`0x801A` не описан в публичном `fapi.h`; `arg` принимает значения 2 и 3, `count` до 4.
Расшифровать без документации прошивки нельзя. Ни подтвердить, ни опровергнуть связь с
`0x800C` по коду не удаётся.

## Практический смысл

Гипотеза «не задан MIB-параметр» конкурирует с гипотезой «PHY-состояние не сходится».
Различить их может только stock-трейс на том же AP: посмотреть, есть ли `0x801A` при **успешном**
подключении stock. Если есть — это фоновый шум и искать надо MIB. Если нет — дефект в
инициализации PHY в RAM-режиме.
