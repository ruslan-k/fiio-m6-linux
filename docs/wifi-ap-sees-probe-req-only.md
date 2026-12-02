# Радио передаёт: AP видит probe request от M6, но ни auth, ни assoc

> **Qualification/correction (2026-12-02):** the causal and no-air/PHY-defect
> conclusions below are not established. The scan-only census used an unsupported
> `dmesg -C` and did not isolate a fresh log; AP absence lacks a matched clock
> window/positive control. Current AP BSSID/interface state also disagrees.
> Preserve raw counts as historical, not as excluded hypotheses. See
> [the reboot audit](approved-ram-reboot-20261202.md).

Boot `9007a937-...`. AP `M6TEST` `be:72:be:fb:e8:a9`, открытый, 2432 МГц. `hostapd -d` пишет
уровень драйвера, включая все принимаемые кадры.

## Наблюдение с AP

```
RX frame da=ff:ff:ff:ff:ff:ff sa=40:ed:98:11:11:57 bssid=ff:ff:ff:ff:ff:ff freq=2432
         ssi_signal=-12 fc=0x40 stype=4 (WLAN_FC_STYPE_PROBE_REQ) len=82
```

За одно окно (scan + CONNECT) пришло **3 probe request** от нашего MAC, все на 2432 МГц,
уровень −12 dBm (то есть устройство лежит рядом).

Больше **ничего**: ни `AUTH`, ни `ASSOC_REQ`, ни `DEAUTH`.

## Что это окончательно доказывает

- TX-тракт устройства **работает**: кадры уходят в эфир, AP их принимает;
- канал правильный (2432), антенна и MAC верные (`40:ed:98:11:11:57`);
- прошивка **не начинает authentication**, хотя получает `MLME_CONNECT_REQ` и отвечает CFM;
- `0x800C` через 5.05 с — вердикт прошивки «я не смогла» на этапе, который в эфире
  не оставляет следов.

Исключены полностью: TX-тракт, канал, MCU-интерфейс (FAPI), доставка запроса, драйвер.
Причина внутри MLME прошивки до момента отправки auth.

## Где искать дальше

Порядок проб request интересен сам по себе: 3 штуки за окно при одном scan + одном CONNECT.
У stock поведение должно быть иным (там pre-join scan идёт как отдельная процедура).
Сравнение с stock-трейсом на этом же AP даст первое расхождение — либо в числе/типе
probe request, либо в том, что stock после них сразу шлёт auth.

Плюс: 3 probe request без auth за 10 с при наличии запроса в прошивке — признак того, что
драйвер ставит `MLME_CONNECT_REQ` в очередь, а прошивка до его обработки не доходит
(возможно, занята pre-join scan).

## Метод

`hostapd -d` с перенаправлением stdout (не `-f`: при `-B` файл создаётся до drop-privileges
и остаётся пустым). Уровень `-d` печатает каждый принятый mgmt-кадр с SA и stype.

## Ограничение

AP видит кадры, которые принял сам. `ASSOC_REQ` с неверным BSSID/другого типа здесь не
появится — но при открытой сети и точном BSSID в CONNECT другой адресации быть не может.
