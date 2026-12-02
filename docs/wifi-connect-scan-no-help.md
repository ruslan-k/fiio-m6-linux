# Connect-scan тоже не помогает: CFM → 5.04 с тишины → `0x800C`, эфир пуст

> **Qualification/correction (2026-12-02):** the causal and no-air/PHY-defect
> conclusions below are not established. The scan-only census used an unsupported
> `dmesg -C` and did not isolate a fresh log; AP absence lacks a matched clock
> window/positive control. Current AP BSSID/interface state also disagrees.
> Preserve raw counts as historical, not as excluded hypotheses. See
> [the reboot audit](approved-ram-reboot-20261202.md).

Boot `9007a937-...`. Попытка **без BSSID** (это заставляет драйвер выполнить внутренний
блокирующий connect-scan на канале, `mlme.c:2736 slsi_mlme_connect_scan`).

## Таймлайн

```
t=1.060  TX 0x2005 ADD_SCAN_REQ        } внутренний connect-scan
t=1.080  RX 0x2105 ADD_SCAN_CFM        }
t=1.163  RX 0x2300 SCAN_IND  ×2        }
t=1.331  RX 0x2301 SCAN_DONE           }
t=1.332  TX 0x2007 ADD_VIF_REQ        RX 0x2107 CFM
t=1.332  TX 0x200f REGISTER_ACTION     RX 0x210f CFM
t=1.355  TX 0x2002 MLME_SET_REQ        RX 0x2102 CFM
t=1.355  TX 0x200b CONNECT_REQ         RX 0x210b CFM
t=6.396  RX 0x2303 CONNECT_IND         0x800C  (+5.04 с)
t=6.396  TX 0x2008 DEL_VIF_REQ         RX 0x2108 CFM
```

## Эфир за окно

```
5 × PROBE_REQ (все — от предшествующего явного скана)
0 × AUTH, 0 × ASSOC_REQ
```
За окно CONNECT (t=1.35…6.40) — **ни одного кадра**.

## Вывод

Connect-scan отработал (прошивка честно отдала SCAN_IND ×2 и DONE), драйвер сразу после этого
отправил CONNECT — и получил тот же результат: 5.04 с тишины и `0x800C`.

Значит:
- прошивка **умеет** работать по нашей команде: скан выполняется полностью;
- но переход "скан → connect" в ней не начинается: ни auth, ни probe, ни частичного
  state machine;
- таймаут 5.0 с стабилен в обоих режимах (5.05 и 5.04), это её внутренний таймер.

## Что это исключает окончательно

Гипотезу №2 из `docs/wifi-no-frames-during-connect.md` (нужен connect-scan перед CONNECT) —
он выполнен, эффекта нет.

Остаются гипотезы 1 и 3: не задано MIB-состояние, которое stock-стек выставляет до CONNECT
(security profile / pre-join параметры), либо прошивка требует процедуру, которую мы
не вызываем вовсе.

## Ограничение

`v=0x2ce8a905` и `0x2b00c805` в потоке — не FAPI id (p1=0x2c/0x2b), это другие категории
сэмплера; они есть в обоих прогонах и не меняются, поэтому причиной быть не могут.
