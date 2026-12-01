# FiiO M6 — Wi-Fi: дифференциальная диагностика stock Android / RAM Linux

Дата: 2026-12-01. Статус: план, не выполненный ремонт. Приоритет: восстановить
обычный WLAN STA на этой же M6 с неизменными kernel/DTB и без Android framework.
Этот документ отменяет причинные выводы о неисправности экземпляра из README,
LOG и нижних разделов docs/wifi-phy-fault-on-stock-android.md, но сохраняет
историю наблюдений. Не редактировать старые планы.

## Доказано

- Владелец подтверждает нормальную ассоциацию, роуминг и browsing в Android
  1.0.4 именно на этой M6. Принимаем это как положительный контроль владельца,
  а не как уже записанный синхронный лабораторный контроль. Постоянный аппаратный
  дефект, делающий WLAN невозможным, **опровергнут**. Прерывистый дефект логически
  не исключён, но не является рабочей гипотезой.
- В stock зарегистрированы PHY 0x801A/3 (8 раз), 0x801A/2 (3 раза), 0xC031,
  0x0053, четыре FAPI 32780 и PSID 2200 not found. Это отдельные события
  неуспешных попыток, не доказательство отказа всей Android-сессии. Тезис
  «одинаковые fault => одинаковая первопричина => железо» ложен.
- Stock loader повторял попытки около 14 с с -11/-2; localmib отсутствует.
  Производственный HCF: /system/etc/wifi/mx140/conf/wlan/wlan.hcf, 2348 B,
  SHA256 91954717407030e108687b1a9a8d91da4a34a9aa01f9d957986b6219fcb1b342.
  Исторически RAM уже достигал HIP4 MIB payload 2340 B, FAPI 13.2, HW 0xA102,
  scan контролируемого AP (-22 dBm) и EFS MAC fallback. Следовательно нельзя
  утверждать, что MX140 никогда не загружался или RX никогда не работал в RAM.
- Последний бриф: wlan0 NO-CARRIER, нет новых SCSC-строк после printk 8,
  нет scan/connect. NO-CARRIER для неассоциированной STA нормален;
  console_loglevel не включает подавленные compile-time/runtime SCSC traces
  и не восстанавливает старые записи. Отсутствие строки не означает отсутствие
  вызова. Сравнивать только один boot UUID и временной интервал.
- Vendor WPA v2.6 требует -c и UID 1010. В hw9 получен PING/PONG. В LOG.md
  отдельно записаны открытые nl80211/AF_PACKET и EADDRINUSE при stale socket.
  Поэтому фраза свежего брифа «syscalls never reach socket layer» не универсальна:
  это иной запуск или неполная трасса; требуется привязка к PID/boot/времени.
  PONG подтверждает IPC, но не MLME.
- netns AP: 0 пакетов в указанном окне не доказывает отсутствия TX; README
  прямо отмечает отсутствие независимого положительного RF-контроля.
- RAM использует stock kernel/DTB, по README kernel
  3.18.14-user-g70eb6b8-dirty #102 (не считать обозначение «4.4-era» версией).
  m6-early-boot.sh монтирует p42 ro,noload, копирует только два собственных
  адреса из p21, затем вызывает ifconfig wlan0 up **до** готовности USB/SSH;
  stderr скрыт, ошибка нефатальна для загрузки. BT использует общий WLBT core;
  успешное BT Inquiry в прошлом не доказывает WLAN TX/association.
- Проверены README.md, LOG.md (верх), plans/README.md, round3/4,
  docs/wifi-phy-fault-on-stock-android.md, boot/README.md, m6-early-boot.sh,
  m6-wifi.sh, diag/wpa-command.c, diag/read-wifi-regdomain.c.
  Приватный путь /mnt/external/Hermes/m6/fiiokernel не доступен консультанту;
  вместо него прочитаны опубликованные исходники FiiOapp. Их соответствие
  локальному дереву и фактически собранному бинарнику нужно сверить.

## Что означает fault: граница знания по исходникам

Источник: [FiiOapp/FiiO_Kernel_Android_M6-M7-M9, master](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9).
Проверенные файлы (номера строк относятся к прочитанной публичной версии):

- [sap_dbg.c:49–58](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/drivers/net/wireless/scsc/sap_dbg.c#L49):
  DEBUG_FAULT_IND просто выводит cpu, faultid, arg, count, timestamp.
  cpu=0x4000 означает PHY, 0x8000 — MAC. Никакого словаря 0x801A/3 или
  классификации этого ID как calibration error в обработчике нет.
- [fapi.h:1977–1988](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/drivers/net/wireless/scsc/fapi.h#L1977):
  faultid 16 бит, arg 32 бит — отдельные поля firmware protocol.
  Не интерпретировать arg 3 как номер антенны, errno или битовую маску без
  matching firmware dictionary.
- [fapi.h:422](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/drivers/net/wireless/scsc/fapi.h#L422):
  32780 = 0x800C = FAPI_RESULTCODE_HOST_REQUEST_FAILED, общий отказ команды,
  не IEEE 802.11 status и не код RF-калибровки.
- [mgt.c:286–287](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/drivers/net/wireless/scsc/mgt.c#L286):
  ошибка загрузки optional local MIB намеренно игнорируется. Отсутствие
  localmib само по себе не является обязательным условием 0x801A: оно одинаково
  в рабочем Android и RAM. Теоретическое влияние конкретных MIB values на PHY
  не исключено, но доказательств связи именно с этим ID нет.
- platform.txt в mgt.c:177–201 читается для логирования, отсутствие ведёт к
  return из slsi_print_platform_id(), а не из slsi_start(). Не подделывать.

Точной расшифровки 0x801A/3 в проверенных host C-файлах и открытом поиске
не найдено. Для числовой семантики нужен словарь/assert map именно FW BUILD_ID
(возможно, соответствующий mx140 debug/log-string артефакт, если он существует);
совпадение числа в другом firmware build не доказательство.

Локальная проверка исходников (подготовка к E1, не отдельный эксперимент,
read-only на хосте, без вывода vendor binaries):
```sh
K=/mnt/external/Hermes/m6/fiiokernel
test -d "$K/drivers/misc/samsung/scsc" || exit 1
git -C "$K" rev-parse HEAD
grep -RinE '0x801a|32794|DEBUG_FAULT_IND|faultid|HOST_REQUEST_FAILED|local_mib|calibrat|firmware_hw_ver|wifiver.info' \
  "$K/drivers/misc/samsung/scsc" "$K/drivers/net/wireless/scsc"
```
Если git metadata отсутствует, фиксировать SHA256 соответствующих C-файлов.
Искать также в реально извлечённых debug-артефактах этой прошивки, если имеются.
Не выдавать результаты поиска по unrelated kernel subsystem за словарь PHY.

## Гипотезы (ранжирование по объяснительной силе, не расшифровка ID)

| Приоритет | Гипотеза | Фальсификатор / критерий снижения приоритета |
|---|---|---|
| H1 | 0x801A/3 — firmware-событие отдельной PHY/MLME попытки, которое stock переживает через retry/recovery или дальнейшую настройку. RAM обрывается до того же успешного этапа. | Полный успешный stock trace показывает, что fault и последующее восстановление относятся к другой операции; matching FW map устанавливает иную семантику. В любом случае ID один не диагноз. |
| H2 | RAM запускает WLAN преждевременно, с иной выбранной firmware/suffix, неполной readiness или состоянием shared WLBT/clock; возможен провал первого старта и отсутствие нормального повторного open. | На свежей RAM с отложенным первым open совпадают FW path/hash/build ID, RF rev, MM_START, WLAN/HIP4/MIB ready, порядок и результат; ассоциация всё ещё падает. Тогда искать выше open, а не reset. |
| H3 | Stock HAL/framework подаёт дополнительные штатные vendor/nl80211 команды (country/regdomain, STA mode, scan/connect параметры, power/coex) либо иначе запускает WPA после readiness. | Доказано совпадение состояния и последовательности команд до MLME и повторных попыток; воспроизведение единственного найденного отличия не изменяет результата. |
| H4 | Несовпадение per-unit input, board/RF configuration или иной PHY state. Не утверждение, что RF calibration испорчена. | Совпадают фактически используемые firmware, HCF, разрешённые input files и stock MAC, подтверждённый RF version; stock и RAM выполняют тот же этап. Ненаблюдаемую внутреннюю калибровку этим полностью не исключить. |
| H5 | Отсутствие localmib, platform.txt, физический дефект. Как самостоятельные причины постоянного отказа — исключить из активного плана. | Рабочий stock без localmib и исходник, игнорирующий его ошибку, уже опровергают обязательность файла. Успешная штатная работа опровергает постоянный дефект. |

## Кто действительно запускает MX140

Публичный исходник показывает основной штатный путь, не зависящий от
Android Binder для собственно reset:

1. [netif.c:133–175, 995–997](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/drivers/net/wireless/scsc/netif.c#L133):
   IFF_UP -> ndo_open = slsi_net_open -> slsi_start; проверка mlme_blocked,
   recovery, затем MAC при первом открытии. Если core уже открыт (например
   BT/clock), часть действий может быть пропущена по refcount/state.
2. [mgt.c:204–330](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/drivers/net/wireless/scsc/mgt.c#L204)
   -> [cm_if.c:394–410](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/drivers/net/wireless/scsc/cm_if.c#L394)
   -> slsi_sm_wlan_service_open -> SCSC_SERVICE_ID_WLAN ->
   [scsc_service.c:515–560](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/drivers/misc/samsung/scsc/scsc_service.c#L515)
   -> mxman_open -> mxman_start при STOPPED.
3. [mxman.c:686–797](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/drivers/misc/samsung/scsc/mxman.c#L686):
   map shared DRAM, fw_init (load/header), mailbox/interrupt/transport setup,
   затем mif->reset(mif,0), ожидание MM_START_IND, RF HW version/BUILD_ID.
   mxman_open:1223–1250 проверяет совместимость и может выбрать другой suffix.
   [platform_mif.c:486–545](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/drivers/misc/samsung/scsc/platform_mif.c#L486)
   выполняет PMU/regmap release и настройку DRAM из DT. Это ответственность
   kernel driver; не воспроизводить вручную GPIO/PMU writes.
4. slsi_start: открытие main MIB и HIP4/service start (либо другая ветка
   CONFIG_SCSC_DOWNLOAD_FILE), optional local MIB, initial MIB get,
   country/default regulatory configuration, STARTED. Затем обычные
   cfg80211/nl80211 scan/connect, WPA, IP. Не путать core ready с WLAN ready.
5. Android может предварительно открыть core через clock/BT, запустить
   нужные init services, HAL и supplicant. Точный Android init service/trigger,
   дополнительные private ioctl и порядок на данной сборке ещё неизвестны:
   определяются E1, не догадкой. Boot README подтверждает отдельную
   зависимость USB от mx140 clock firmware; не удалять ранний firmware staging.
   Также mxman.c:227–236 пишет /data/misc/conn/.wifiver.info: это запись версии,
   не доказанная калибровка. В RAM /data, если нужен, должен быть tmpfs/ramfs,
   а не stock data. Не монтировать stock data rw ради этого файла.

## Firmware / калибровка / защищённые разделы

[mx140_file.c:58–100,111–185,214–250,300–326,460–509](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/drivers/misc/samsung/scsc/mx140_file.c#L58)
задаёт выбор firmware по RF HW, варианты _11/_10/_00 и catch-all (другая
compile-time ветка S612/S611), пути variant/conf и отдельный device-conf path.
Flat firmware bin и variant/conf HCF — разные inputs. Наличие mx140.bin
не доказывает, что именно его загрузили. Loader с own-file проверяет
наличие базовой FS и возвращает EAGAIN, если её нет.

| Input | Роль и место | Правило |
|---|---|---|
| kernel, DTB, PMU/clock/interrupt/shared memory | Stock kernel/DTB, необходимы для transport/reset; ранняя USB clock firmware в RAM | Не изменять kernel/DTB; никакого devmem, GPIO, unbind, forced RF-test. |
| Production FW | /system/etc/wifi, выбранный mx140 image/suffix; исходник допускает legacy/compile-time path | Сверять фактически загруженный filename, BUILD_ID, RF revision и hash; p42 stock system только ro,noload. Не менять firmware_variant/hw_ver наугад. |
| wlan.hcf | /system/etc/wifi/mx140/conf/wlan/wlan.hcf, main configuration, подтверждён HIP4 | Сверять stock SHA; не менять байты. HCF может содержать PHY/regulatory параметры, но не доказано, что это per-unit calibration. |
| localmib.hcf | Optional override, отсутствует на рабочем stock | Не создавать/заменять. |
| platform.txt | Логирование platform ID в проверенном host code | Не создавать; runtime наличие на stock проверить только если нужно. |
| mac.txt | maddr_file, device-conf, путь строится отдельно от variant/conf: не считать плоский и variant пути эквивалентными | MAC identity, не RF calibration; если отсутствует, штатный EFS fallback. |
| /efs/wifi/.mac.info | [mgt.c:105–175](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/drivers/net/wireless/scsc/mgt.c#L105) и Kconfig:152–154; p21 factory/EFS, RAM уже копирует свою identity | Проверить совпадение локально, публиковать boolean. Никогда не писать EFS, не копировать чужой MAC. |
| RF OTP/eFuse, NVRAM, другие factory blobs | Наличие и формат на M6 не установлены. Ни рассмотренные MAC функции, ни 0x801A не доказывают чтение RF calibration из EFS. Firmware может получать данные самостоятельно | Только source trace и штатные logs; без чтения/записи произвольных registers, без полного EFS dump. Не переносить calibration даже с другой M6. |
| /data/misc/wifi, /data/misc/conn | Android state/profiles/version file; не доказанная factory calibration | Не экспортировать профили, не монтировать stock data для RAM тестов. Только private fresh RAM config, update_config=0. |

Точный перечень обязательных per-unit RF данных нельзя честно установить
без matching firmware документации/trace. Известный per-unit input — MAC.
Факт рабочей Android-связи доказывает пригодность штатной комбинации
аппаратуры и конфигурации, но не место хранения калибровки.

## Ровно три эксперимента

Общие gates: владелец выполняет локально; консультант не подключён к M6.
Команды ниже — известные Linux/Android interfaces и существующие repo helpers,
не отчёт об их запуске. Не угадывать serial, IP, device nodes, sysfs writes
или vendor ioctl. Проверять command -v, права, boot UUID, identity, время,
свободное RAM и USB recovery до запуска. Сохранять вывод на хосте приватно
(umask 077), только обезличенные milestones в GitHub. Нет PSK в argv/log,
нет -K, нет полного logcat/dumpsys/net profiles в репозитории.
Ни одного flash/format, kernel rebuild, partition write, RF override.
Stock Android используется только как наблюдаемый нормальный рабочий режим;
не менять persistent settings, не создавать новый профиль в Android.
При RAM hang/потере USB/неожиданном reboot остановиться; штатный reboot
в stock — общий одно-командный rollback из работающей RAM shell, проверить
фактический возврат Android. Если reboot невозможен, физический Power+Play
по boot/README; не повторять автоматические команды при зависании.
Перед E2/E3 использовать подтверждённый fastboot stage/boot, pinned SSH и
accept guard, с возможностью физического возврата. Stock ext4 только ro,noload.

### E1 — получить положительную stock-трассу, не трогая Android

Гипотезы H1/H2/H3. На уже подключённом к знакомому WPA2 AP Android 1.0.4,
или после обычной штатной загрузки с ранее сохранённым профилем.
Не выполнять svc wifi enable/disable, settings put или повторный connect,
поскольку они могут сохранять state. Для наблюдения обычного auto-reconnect
использовать следующий штатный boot владельца (не искусственно вызывать reboot
этим экспериментом). Одинаковый BSSID, channel, security и близкое время для RAM.
Предварительно положительный контроль: Android действительно передаёт данные
через Wi-Fi, не другой интерфейс. Команды в локальной root shell Android:

```sh
getprop sys.boot_completed
uname -r
cat /proc/sys/kernel/random/boot_id
cat /proc/uptime
ip link show wlan0
ip -4 addr show dev wlan0
ip route show dev wlan0
getprop | grep -Ei 'init\.svc\..*(wifi|wpa|supplicant|conn)|wifi\.interface'
ps | grep -Ei 'wpa|wifi|conn|netd'
dmesg | grep -Ei 'mx140|mxman|scsc|slsi|hip4|MM_START_IND|RF_CHIP_VERSION|WLBT FW|FAULT_IND|FAPI|MIB'
for p in /sys/module/scsc*/parameters /sys/module/slsi*/parameters; do
  [ -d "$p" ] || continue
  for n in base_dir firmware_variant firmware_hw_ver mib_file local_mib_file maddr_file; do
    [ ! -r "$p/$n" ] || { printf '%s=' "$p/$n"; cat "$p/$n"; }
  done
done
for f in /system/etc/wifi/mx140*.bin /system/etc/wifi/mx140/conf/wlan/wlan.hcf; do
  [ ! -f "$f" ] || sha256sum "$f"
done
```
Дополнительно read-only (при наличии): dumpsys wifi для фактических
CONNECTED/BSSID/frequency, DHCP и состояния supplicant; logcat -d -b main
и -b system для WifiStateMachine/WifiNative/HAL; просмотреть найденные
/proc/drivers/mxman_info только безопасные version files, если существуют;
ip route и ping -I wlan0 -c 3 -W 2 к фактическому gateway из маршрута.
Не публиковать сырые выводы. Из stock init .rc и доступных /system/etc/init
выбрать только wifi-related service/trigger lines (поиск на хосте по уже
извлечённому stock ramdisk и system, не запускать init service вручную).
Сопоставить: service start / first IFF_UP / FW retries / final FW path
и BUILD_ID / MM_START / HIP4 / MIB / MAC / country / scan / connect result /
последующая WPA success и DHCP; проверить состояние Bluetooth.
Зафиксировать, каких milestones не видно, не заменять их предположениями.

Ожидание: успешная связь даже после fault burst, либо успешная попытка
без него; в первом случае фальсифицирован тезис «0x801A фатален для устройства»,
во втором fault не является необходимым для WLAN start. Если stock не удаётся
зафиксировать подключённым — E1 INVALID, не объявлять железо дефектным.
Отсутствие ранних логов из-за ring overwrite также INVALID для сравнения boot.
Риск: минимальный, чтение; локальные logs могут содержать identifiers.
Rollback: никакого состояния устройства не меняли; закрыть диагностическую
shell командой exit. Приватный вывод остаётся на хосте.

### E2 — первый WLAN open только после accepted RAM boot

Гипотеза H2. Подготовить отдельный одноразовый RAM image из проверенного
build, неизменные kernel/DTB и firmware staging; единственное изменение —
не вызывать ранний ifconfig wlan0 up. Сохранить original image, не править
рабочую ветку. На хосте из чистого checkout (или копии с теми же private inputs):

```sh
git worktree add --detach ../m6-wifi-deferred HEAD
cd ../m6-wifi-deferred
python3 - <<'PY'
from pathlib import Path
p=Path('player/boards/fiio_m6/boot/m6-early-boot.sh')
s=p.read_text()
old="ifconfig wlan0 up 2>/dev/null && echo 'M6_WLAN_IFACE_UP'"
assert s.count(old)==1
p.write_text(s.replace(old, "echo 'M6_WLAN_IFACE_DEFERRED'"))
PY
git diff --check
git diff -- player/boards/fiio_m6/boot/m6-early-boot.sh
```
Собрать через существующие build_initramfs.py/build_ram_adapter.py с ранее
принятыми аргументами (boot/README), отдельным output; сравнить kernel/DTB,
rootfs/firmware inputs, manifest, тесты. Если тест ожидает старый marker,
не игнорировать — проверить только это ожидаемое отличие. Не запускать
m6-early-boot.sh на живой системе. Boot один раз по проверенной процедуре,
accept guard, не открывать BT/H4. Не изменять clock staging. Если wlan0
уже UP до команды, E2 INVALID (другой инициатор), не делать down/up наугад.

В accepted RAM shell проверить mountinfo (stock ro,noload/norecovery;
 /data не stock rw), HCF и совпадение FW inputs/EFS MAC (как E1). Затем:

```sh
test -f /etc/m6-boot-id && test -f /run/m6-boot-accepted || exit 1
cat /proc/sys/kernel/random/boot_id
cat /proc/uptime
cat /proc/mounts
ip link show wlan0
dmesg > /run/wifi-before-open.log
ifconfig wlan0 up
rc=$?
printf 'WLAN_OPEN_RC=%s\n' "$rc"
cat /proc/uptime
ip link show wlan0
dmesg > /run/wifi-after-open.log
```
Одна попытка; наблюдать через host watchdog/существующий bounded SSH
(до 45 с), сохранять обе полные snapshots приватно. Если ip отсутствует,
использовать ifconfig wlan0 для readback, не считать unknown flags PASS.
Если shell-команда блокируется в kernel, host timeout не гарантирует
отмену D-state: STOP, штатное восстановление, не повторять. Сопоставить
E1 firmware path/build ID/RF rev, MM_START, service/HIP4/main MIB, регдом.
Read-only nl80211 GET_REG через уже собранный из diag/read-wifi-regdomain.c
helper (если доступен, не предполагать путь), также per-wiphy channels
через iw, если уже есть. Нет потребности менять printk или debugfs.
При исчезновении fault и восстановлении WLAN readiness H2 усилена, но
причина конкретного fault ещё не доказана. Если совпадают milestones и
результат всё ещё отрицательный, H2 как объяснение понижена, переход к H3.
Если open fails, не запускать WPA; разбирать первый отсутствующий milestone,
не подменять firmware. Если core уже поднят USB clock — это записать как
ограничение, тест проверяет первый WLAN open, не обязательно первый core boot.
Риск: возможное зависание общего WLBT/USB, потеря SSH; не трогать PMU.
Rollback устройства: reboot из RAM в stock (одна команда); исходный
образ не изменён. Rollback хостовой рабочей копии после удаления
отдельного output (держать его вне worktree): из исходного checkout
git worktree remove --force ../m6-wifi-deferred (только этот test worktree).

### E3 — один штатный connect/retry window после readiness

Гипотезы H1/H3. Только если E1 положительный и E2 дошёл до WLAN ready;
сравнить уже существующий нормальный AP, без netns и без изменения AP.
На stock сравнить реальные init arguments, наличие vendor HAL операций,
country, channel, auth/assoc, scan request, порядок readiness. Если найдено
отличие до connect, разрешён только **один** документированный,
обратимый штатный userspace шаг, с доказанным ABI и rollback reboot.
Например, отложенный запуск supplicant после готовности (базовый вариант
ниже); дополнительные vendor ioctl не угадывать. Если необходимый шаг
не установлен по source/trace, результат blocked, а не придуманный ioctl.
Не устанавливать другую country code: при реальном несовпадении сначала
установить причину по штатному country path. Не менять regulatory limits.

На accepted RAM, без другого WPA PID, штатный helper и приватный профиль
/run/m6-wpa/state/wpa.conf (уже существующий формат из round3; owner
подаёт через защищённый stdin, не argv; ctrl_interface=/var/run/wpa_supplicant,
update_config=0, один знакомый WPA2 AP, disabled=1, владелец UID 1010,
mode 0600). Не печатать config. Проверить отсутствие чужого владельца
ctrl socket, не удалять stale sockets на живой сессии; свежий boot при конфликте.
Команды в RAM shell, все вызовы ограничены снаружи по времени:

```sh
test -f /run/m6-boot-accepted || exit 1
test -s /run/m6-wpa/state/wpa.conf || exit 1
W=/run/m6-wpa/wpa-command
test -x "$W" || exit 1
/etc/m6-wifi.sh start || exit 1
"$W" PING
"$W" SCAN
sleep 8
"$W" SCAN_RESULTS
"$W" STATUS
"$W" LIST_NETWORKS
# STOP here unless scan succeeded and the sole network is disabled, id 0.
# After manual verification, execute the next line separately:
"$W" "ENABLE_NETWORK 0"
```
Команда ENABLE_NETWORK 0 только если LIST_NETWORKS (проверить локально
до enable) подтверждает единственный network id 0 и disabled state;
если иначе — STOP. Не запускать wpa-monitor (сам вызывает REASSOCIATE).
Проверять фактические OK/PONG, SCAN_RESULTS и завершение scan event/log,
не принимать sleep за scan completion. Если SCAN не даёт результата,
не выполнять ENABLE_NETWORK; это отдельная граница failure. При старте
единственный disabled profile не должен инициировать connect заранее.
Одна bounded association window до 60 с, штатные автоматические retries
допустимы, фиксировать их количество и факт перехода после первого FAULT_IND;
не останавливать на одном 0x801A, если core продолжает работать. Stop при
panic, MLME blocked, transport loss, повторяющихся recovery без прогресса,
или deadline. STATUS helper повторять с host timestamps, dmesg before/after.
Ожидаем wpa_state=COMPLETED, AP station associated и подтверждение WPA2
four-way (supplicant success/соответствующий AP log), не просто PONG.
Если stock и RAM с одинаковым AP и validated readiness различаются уже на
SCAN, это не DHCP и не handshake. Если scan работает, но connect нет,
локализовать MLME; если assoc есть, но handshake не завершён — WPA этап.
Если выбранное отличие устранено и failure тот же, оно не причина.

Только после COMPLETED — DHCP, используя проверенный RAM-only lease hook
из прежней процедуры round3, если он реально существует и проверен;
иначе подготовить и проверить offline, не вызывать неизвестный default
udhcpc script. Изолировать только wlan0, не менять USB default route/DNS.
Известная форма BusyBox: udhcpc -i wlan0 -n -q -t 3 -T 3 -s "$LEASE_HOOK",
где LEASE_HOOK задаёт владелец на проверенный RAM-only executable; без него
не запускать. Проверить ACK, IPv4/prefix, gateway из lease, route и
ping -I wlan0 -c 3 -W 2 "$GATEWAY" (GATEWAY — реально выданный IPv4,
не предполагаемый адрес). AP и DHCP server не модифицировать.
При успехе повторить именно E2/E3 workflow на второй свежей RAM загрузке
(репликация, не четвёртая гипотеза). Риск: обычные RF retries,
shared core recovery, нарушение USB маршрута при неаудированном hook.
Rollback: из RAM одна команда reboot, весь WPA profile, PID, IP/routes
и logs исчезают; предварительно вывести обезличенные результаты на хост.
Нормальный завершённый тест можно остановить /etc/m6-wifi.sh stop,
но это само по себе не удаляет DHCP state, поэтому полный rollback — reboot.

## Порядок отказа от тупиков

1. Немедленно исключить driver unbind/rebind, ручной reset/GPIO/PMU и
   RF-test mode. Вмешательство в общий WLBT может уронить USB, а stock source
   уже даёт нормальный lifecycle. Не восстанавливать этот путь.
2. Исключить MIB replacement/flat overlay, создание localmib/platform.txt,
   чужие EFS/MAC/калибровки и подбор firmware suffix. Основной HCF уже
   совпадает, local MIB optional, platform ID лишь логируется. Остаётся
   только read-only parity фактически используемых файлов.
3. Исключить новый netns AP/monitor цикл: предыдущий нулевой capture
   без positive control не устанавливает отсутствие TX; сначала сравнить
   с AP, где эта же M6 заведомо работает в Android.
4. Прекратить socket hunting как направление ремонта PHY. Один PING/STATUS
   gate с известным control path и UID остаётся; возвращаться к IPC только
   при конкретном errno/невозможности PONG в новом запуске. После PONG
   расследовать MLME/firmware, не менять сокеты. Не повторять очистку stale
   socket на живой сессии.

## PASS / FAIL / INVALID / STOP

- Stock PASS для E1: нормальная ассоциация, WPA2 success, DHCP/IP,
  gateway reachable по wlan0, с boot UUID и BSSID/каналом, без опоры на
  cellular/USB. Это положительный контроль, а не RAM PASS.
- RAM Wi-Fi PASS (plans/README.md): на двух свежих RAM boots неизменного
  kernel/DTB association + WPA2 four-way + DHCP ACK + gateway ping через
  wlan0, каждый раз с сохранённым доказательством; не просто scan/PONG/IP.
  Дополнительный функциональный контроль — DNS/HTTPS через wlan0 и
  нормальный reconnect, не замена четырёх обязательных gates.
- RAM FAIL: при положительном stock и корректных сравнимых условиях RAM
  не проходит конкретный milestone; фиксировать первый отказ и статус
  «software bring-up unresolved», а не «hardware defect». INVALID:
  нет stock positive, различный AP/firmware неизвестного происхождения,
  неполный trace, неизвестная identity или незавершённый test window.
- Hardware-defective/unfixable: **сейчас такой вывод запрещён фактами**.
  Даже повторные сбои обеих ОС не доказывают аппаратный дефект автоматически.
  Для пересмотра потребовались бы повторяемые отказы на полностью штатном
  Android с ранее работавшим AP и независимым положительным AP/client
  контролем, нормальная заводская конфигурация, исключение firmware/state
  и независимое аппаратное подтверждение (vendor RF/электрическая диагностика
  или установленный физический дефект). Не делать destructive tests,
  не покупать другую M6 ради текущего software bring-up. Даже тогда
  «неустранимо в software» относится к подтверждённому физическому дефекту,
  а не к одному fault code.
- Если после E1–E3 отличия не найдены или требуемый Android-only ABI нельзя
  воспроизвести без запрещённых изменений: STOP, задокументировать точный
  blocker. Это не доказательство невозможности вообще.

Следующий шаг владельца: E1, затем E2, затем E3 только после gates.
В LOG добавить по фактическому исполнению boot UUID, firmware build/RF rev,
first failing milestone, PASS/FAIL/INVALID, rollback; без сырых секретов.
Этот коммит содержит только план, не изменения кода, не runtime-проверку.
