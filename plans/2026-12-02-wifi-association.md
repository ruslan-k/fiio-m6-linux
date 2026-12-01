# FiiO M6 — WLAN STA: от доказанного запуска сервиса до WPA2/DHCP

Дата плана: 2026-12-02. База: 41b1b41a4da1faeb902f85ae199f10543fadd7ff.
Статус: независимый разбор и план экспериментов, **не выполненный ремонт**.
Только RAM Linux, штатное ядро 3.18.14-user-g70eb6b8-dirty #102, Samsung S610
(RF 0x20b0). Этот раунд заменяет причинные выводы старых документов о
мертвом firmware, недостижимом slsi_scan и обязательной активации STA перед
сканом; исторические наблюдения сохраняются. Предыдущие планы не редактировать.

## 0. Решение на текущий момент

Первый следующий тест — не ACTIVATE, не RF-калибровка, не новый HCF. Нужен
корректный наблюдатель multicast scan events, отдельный dump BSS и независимый
запрос через iw; затем (если результат действительно пуст) измерить
MLME_ADD_SCAN_REQ/CFM и MLME_SCAN_IND/DONE_IND через существующий HIP4 sampler.
Только после локализации пробовать штатный CONNECT или vendor WPA.
В публичном исходнике обычный scan работает **до** создания firmware STA VIF.
Отсутствие ADD_VIF перед первым scan ожидаемо, а не признак ошибки.

### Источники и граница достоверности

Прочитаны на базе 41b1b41: LOG.md (верх), plans/README.md,
plans/2026-12-01-wifi-analysis.md, docs/wifi-service-starts-scan-fails.md,
docs/wifi-scan-irq-liveness.md, docs/wifi-scan-never-reaches-driver.md,
docs/wifi-regdomain-excluded.md, docs/wifi-firmware-alive-correction.md,
docs/wifi-stock-positive-trace.md, docs/wifi-scan-returns-empty.md,
docs/wifi-scan-netif-excluded.md, docs/wifi-core-up-association-missing.md,
docs/wifi-wext-unsupported.md, diag/btstack-scsc/wscan_nl.c,
diag/btstack-scsc/nl80211_probe2.c, player/boards/fiio_m6/boot/m6-wifi.sh.

В дереве проекта исходников ядра нет. Номера ниже получены непосредственно из
[FiiOapp/FiiO_Kernel_Android_M6-M7-M9, master](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9),
а не из локального fiiokernel владельца. Это важное ограничение: соответствие
vendor binary #102 и публичного дерева не доказано. Сверить локальный source
перед интерпретацией return values, Kconfig, struct layout и sampler ABI.
Локальные файлы и физический M6 консультанту недоступны; команды ниже
предложены, не прогнаны на устройстве.

## 1. Доказано

- Boot 14e37346-b2e9-4265-b0df-18c1db831308: ifconfig wlan0 up
  выполняет slsi_net_open -> WLAN service open/start -> HIP4 -> MIB payload
  2340 B -> slsi_start, HW 0xA102, 2.4 GHz yes / 5 GHz no, штатный MAC из EFS.
  Не смешивать с другими boot UUID, где core был открыт Bluetooth, или с
  потерянным началом dmesg.
- Stock positive trace: ассоциация, DHCP, RSSI -43 на этом экземпляре.
  0xC031/0x2004 и 0x0053/0x13C3 встречаются также в рабочем Android;
  0x801A/3 встречается уже после ассоциации. Старый вывод LOG.md о
  доказанной аппаратной неисправности противоречит этому контролю.
  Постоянный отказ RF исключен; прерывистый сбой не исключен.
- IFF_UP выставлен, NO-CARRIER и operstate down нормальны до association.
  WEXT ioctl возвращают EINVAL; ранее rfkill soft/hard=0. В текущем boot
  перепроверить состояние только как preflight, а не открывать новый раунд.
- GET_WIPHY: 14 каналов 2.4 GHz, DISABLED=0; 1–13 без показанного запрета.
  Канал 14 не использовать в контрольном тесте. Отсутствие NLA_F_NESTED
  в ответах старого ядра не означает, что их payload не nested.
- Последний probe: send=28, seq=500, NLMSG_ERROR error=0. При условии
  совпадения отправленного сообщения и ACK это доказывает вызов slsi_scan
  и успешный возврат операции, не завершение RF-скана.
- IRQ 408 idle 103/103/103, scan 103->107: коррелированная активность
  транспорта. Это не доказательство конкретного MLME_ADD_SCAN_CFM,
  наличия probe frames в эфире или правильной обработки scan_id.
- Не наблюдали ни BSS, ни multicast completion, ни предупреждения watchdog
  в течение 30 s. Отрицательное наблюдение имеет силу только в пределах
  фактически использованного наблюдателя и доступного ring buffer.
- Vendor WPA v2.6 ранее запускался, требовал -c и UID 1010; были PING/PONG
  и stale socket/EADDRINUSE. В текущем boot WPA не запускался. PONG не
  означает готовность RF. Скрипт m6-wifi.sh уже реализует часть lifecycle.

## 2. Критические исправления трактовки исходников

Все пути в этом разделе относительны корню публичного дерева ядра.

### 2.1. ACK, completion и dump — три разных результата

- [net/wireless/nl80211.c:5778–5998](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/net/wireless/nl80211.c#L5778):
  nl80211_trigger_scan записывает rdev->scan_req, вызывает rdev_scan
  (5984), при нуле отправляет scan-start и возвращает err. ACK принадлежит
  unicast запросу; для scan completion нужен подписанный listener.
- [net/wireless/scan.c:165–249](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/net/wireless/scan.c#L165):
  cfg80211_scan_done отмечает request и queue_work; рабочая функция снимает
  rdev->scan_req и отправляет scan-result event. Даже немедленное
  cfg80211_scan_done не означает немедленный multicast до ACK.
- NEW_SCAN_RESULTS / SCAN_ABORTED — multicast, GET_SCAN — отдельный unicast
  multipart dump, который заканчивается NLMSG_DONE (не обязательно BSS).
  Без подписки отсутствие events ничего не доказывает. Нельзя путать
  ответ с seq=0 и ACK; ждать matching seq/embedded request и sender kernel.
  BSS cache может содержать старые результаты; нужен age/seen timestamp
  и совпадение с контрольным AP.

### 2.2. В опубликованном wscan_nl.c есть реальный дефект

В diag/btstack-scsc/wscan_nl.c вручную определены SCAN_SSIDS=7,
SCAN_FREQUENCIES=118. Это **не ABI этих атрибутов**. В
[include/uapi/linux/nl80211.h:1791–1860](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/include/uapi/linux/nl80211.h#L1791)
7 = KEY_DATA, SCAN_FREQUENCIES=44, SCAN_SSIDS=45. Также исходный trigger
не запрашивает NLM_F_ACK, wait_ack читает только первое nlmsghdr в datagram,
не проверяет seq/sender, не подписывается на группу scan и может ждать
бесконечно. famid=19 — измеренный ID одной загрузки, не ABI.
Последний лог send=28 соответствует заголовкам 20 B + IFINDEX attr 8 B,
т.е. если лог полный, SCAN_SSIDS вообще отсутствовал (passive scan).
Этот лог не соответствует старой версии исходника с with_ssid=1 (36 B).
Возможно, исправленный probe существует только локально: запросить его
SHA, полный hexdump именно последней отправки и исходник. Нельзя переносить
дефект старого файла на новый бинарник без проверки.

Итак, гипотеза «cfg80211 отвергает форму запроса, несмотря на совпадающий
ACK» исключена для последнего принятого запроса. Но правильность активного
scan и наблюдения completion/dump еще НЕ доказана. Не повторять хаотичные
перестановки attrs; один контроль iw, затем только воспроизводимый probe.

Если iw недоступен, собрать на хосте ARM32 userspace iw с libnl (либо
статически с musl/libnl) или переписать probe на matching UAPI header.
Без пересборки ядра. Минимальные требования к probe:

1. CTRL_CMD_GETFAMILY по имени nl80211; разобрать CTRL_ATTR_MCAST_GROUPS
   по вложенным NAME/ID, подписать отдельный socket через
   NETLINK_ADD_MEMBERSHIP на группу scan **до** trigger, получить IFINDEX
   через if_nametoindex. Не угадывать ID.
2. Trigger NLM_F_REQUEST|NLM_F_ACK, уникальный seq, IFINDEX и для активного
   wildcard SCAN_SSIDS nested с child type=1, len=NLA_HDRLEN. Для passive
   SCAN_SSIDS отсутствует. Опционально один SCAN_FREQUENCIES child u32.
3. poll с CLOCK_MONOTONIC deadline, recvmsg с проверкой MSG_TRUNC,
   NLMSG_OK/NLMSG_NEXT, NLA_ALIGN, маска NLA_TYPE_MASK, границы length,
   NLMSG_ERROR, NLMSG_DONE, NLM_F_DUMP_INTR, ENOBUFS. Сохранить все
   scan events нужного IFINDEX и wiphy, даже если событие раньше ACK.
4. GET_SCAN отдельным запросом NLM_F_REQUEST|NLM_F_DUMP после completion
   или на дедлайне; считать только валидные BSS, выводить freq/BSSID/age,
   число сообщений и итоговый DONE. ACK не завершает multipart dump.
5. Тесты на хосте: passive 28 B, active wildcard 36 B, два nlmsghdr в
   datagram, async событие до ACK, пустой DONE, BSS+DONE, чужой seq,
   error, malformed/truncated, no response deadline. Сверить с iw.
   Не менять код проекта до результата этого плана.

### 2.3. Гипотеза A: положительный return практически исключена source review

- [drivers/net/wireless/scsc/cfg80211_ops.c:398–585](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/drivers/net/wireless/scsc/cfg80211_ops.c#L398):
  scan_mutex берется на 437; stale scan -> -EBUSY; initial_scan выбирает
  INITIAL_SCAN и сбрасывается на 476; на 538 вызывается slsi_mlme_add_scan.
  552–574 действительно содержат r>0 -> Nothing to be done ->
  cfg80211_scan_done(false) -> r=0; r<0 -> -EIO; r=0 -> scan_req +
  delayed work. Наличие ветки r>0 не означает ее достижимость.
- [mlme.c:1329–1458](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/drivers/net/wireless/scsc/mlme.c#L1329):
  r инициализирован нулем. WlanLite -> -EOPNOTSUPP, allocation -> -ENOMEM,
  invalid MAC pointer -> -EINVAL, helper errors -> r, missing CFM -> -EIO,
  firmware result_code != SUCCESS -> -EINVAL (не положительный result_code).
  Для обычного gscan=NULL, wait_for_ind=false ветка 1446–1458.
  [mlme.c:1083–1172,1174–1211](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/drivers/net/wireless/scsc/mlme.c#L1083):
  helpers channel list и SSID возвращают 0 или отрицательное -EINVAL;
  supported_band может фильтровать канал, но zero valid channels дает
  -EINVAL. В опубликованной обычной ветке нет ни проверки activated,
  ни положительного отказа из-за device_state, ни MLME_IF precondition.
  Запрос fapi_alloc(..., MLME_ADD_SCAN_REQ, 0, ...) глобальный, scan_id
  включает ifnum; slsi_mlme_req_cfm(sdev,NULL,...) использует global sig_wait.
  Ответ на вопрос A: **нет найденного штатного условия положительного
  возврата для этого пути**. Если бинарник действительно возвращает >0,
  нужен доказанный runtime return или локальный diff, не догадка.
- [mgt.c:3856–3874](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/drivers/net/wireless/scsc/mgt.c#L3856):
  watchdog предупреждает только если scan_req еще существует; requeue
  может продлить ожидание на второй интервал. Нормальный DONE, cleanup,
  canceled work, worker starvation и недоступные логи объясняют тишину.
  Отсутствие WARN не доказывает r>0 и не доказывает, что таймер не ставился.

### 2.4. Гипотезы B/C/D

- [cfg80211_ops.c:717–981](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/drivers/net/wireless/scsc/cfg80211_ops.c#L717):
  slsi_connect проверяет STARTED (744), iftype, sta state; при отсутствии
  BSS и без явного BSSID делает slsi_mlme_connect_scan **до** ADD_VIF
  (857–900). При явном BSSID допускает отсутствие sta_bss (901–905).
  ADD_VIF (911), slsi_vif_activated (915), register_action_frame (919),
  затем MLME_CONNECT (957). [mlme.c:783–825](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/drivers/net/wireless/scsc/mlme.c#L783)
  проверяет ADD_VIF_CFM result; [mgt.c:1456–1489](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/drivers/net/wireless/scsc/mgt.c#L1456)
  выставляет activated=true локально после успешного ADD_VIF, это не
  отдельный FAPI ACTIVATE. Таблица [cfg80211_ops.c:2690–2720](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/drivers/net/wireless/scsc/cfg80211_ops.c#L2690)
  имеет .connect/.disconnect, но не .auth/.assoc; AUTHENTICATE не тот
  интерфейс. Не пытаться вызвать его как обязательный шаг.
- [rx.c:300–365,468–560](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/drivers/net/wireless/scsc/rx.c#L300):
  для nonblocking scan IND берет тот же scan_mutex; DONE берет vif_mutex
  затем scan_mutex, отменяет delayed work и вызывает slsi_scan_complete.
  В обычном пути DONE не может пройти проверку scan_req до его установки
  под тем же mutex. Гонка C в предложенном виде несовместима с этими
  блокировками; остаются misrouting, blocking-scan flag, teardown, иной
  локальный код. scan_complete:480–481 early return при NULL request,
  490–525 передает BSS и завершает cfg80211 request.
- [sap_mlme.c:267–330](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/drivers/net/wireless/scsc/sap_mlme.c#L267):
  slsi_rx_blocking_signals сначала, затем dispatch scan DONE по scan_id>>8,
  scan IND по vif или scan_id>>8; проверить получателя, enqueue и worker.
  [rx.c:106–138](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/drivers/net/wireless/scsc/rx.c#L106)
  преобразует firmware freq и RSSI, ищет channel, вызывает
  cfg80211_inform_bss_frame. Наличие IND без BSS означает проверять этот
  участок, result limit, cache и routing, а не запускать RF reset.
- [netif.c:133–180](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/drivers/net/wireless/scsc/netif.c#L133)
  slsi_net_open -> slsi_start, MAC и initial_scan=true на первом open;
  [mgt.c:204–330](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/drivers/net/wireless/scsc/mgt.c#L204)
  штатный service start заканчивается device_state=STARTED.
  [drivers/misc/samsung/scsc/mxman.c:686–797](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/drivers/misc/samsung/scsc/mxman.c#L686)
  MM_START_IND — handshake MX core внутри штатного open/start, а не
  отдельная Android userspace команда. Сервис + MIB уже успешно подняты;
  D возможна только как конкретное, измеренное отличие локального дерева,
  shared-core refcount / power/coex или штатной vendor команды после старта.

## 3. Гипотезы — ранжирование

Ранжирование по информационной ценности, правдоподобию и цене проверки;
проценты не присваиваются. Доказанная несовместимость с публичным исходником
не равна доказательству поведения иного vendor binary.

### H1. Ошибка наблюдения/старого probe или passive вместо active (высокий)
ACK есть, но нет подписки на scan multicast в опубликованном коде; возможны
неверные attrs, неверная обработка multipart, старый бинарник, потеря логов.
falsified if: независимый iw и проверенный probe на одном контролируемом AP
дают корректный ACK, listener готов до trigger, completion проверен, GET_SCAN
заканчивается DONE без BSS; проблема остается после доказанного active scan.
Если completion отсутствует в обоих и ftrace подтверждает отсутствие
cfg80211_scan_done, это уже реальная проблема ниже наблюдателя.

### H2. Реальный завершенный scan с нулем BSS (высокий после H1)
CFM SUCCESS и DONE без scan IND; initial/full scan, dwell/SSID/channel list,
firmware scan policy, RX/PHY или штатная vendor настройка. Не путать с
мертвым firmware. Исторический RAM scan AP -22 dBm делает тотальный
постоянный отказ RX маловероятным.
falsified if: в HIP/UDI присутствуют валидные SCAN_IND нужного scan_id и
частоты либо свежий BSS контрольного AP в GET_SCAN.

### H3. IND получен HIP, но теряется в SAP/worker/cache/cfg80211 (средний)
CFM и IND/DONE могут приходить при ошибочном vif/scan_id, блокирующем
waiter или застрявшей workqueue; либо cfg80211 не принимает BSS.
falsified if: трасса показывает корректный dispatch, cfg80211_inform_bss_frame
и свежий BSS в dump, либо HIP на самом деле не получает SCAN_IND/DONE.

### H4. Отличие initial scan / full scan или отсутствующая штатная
userspace настройка в RAM (средний)
Android может задавать IE, iftype, vendor command, power/coex. Ищем точную
дельту, а не копируем Android framework целиком. D как отдельный MM_START
handshake имеет низкий приоритет.
falsified if: начальный и второй scan с одинаковыми параметрами одинаково
падают; успешный stock trace и RAM совпадают до первого несовпадающего
FAPI результата, а воспроизведение единственной найденной штатной настройки
не меняет результат.

### H5. A: positive return / fast empty completion (очень низкий)
Публичный обычный slsi_mlme_add_scan возвращает 0/negative.
falsified if: kretprobe на matching binary фиксирует r=0 либо полный
обычный CFM-success -> scan_req -> DONE/timeout путь. При r>0 сохранить
точный local source diff и call stack; не назначать виновником VIF заранее.

### H6. B: STA VIF не активирован (исключена как условие обычного scan;
открыта для CONNECT)
slsi_connect_scan до ADD_VIF и глобальный ADD_SCAN доказывают отсутствие
такой предпосылки в публичной реализации.
falsified if: успешный stock первый scan до ADD_VIF или успешный RAM scan
при activated=false; для отдельной association гипотезы — ADD_VIF_CFM
SUCCESS, slsi_vif_activated=0, последующий CONNECT_REQ, а отказ позднее.

### H7. C: DONE раньше установки scan_req (очень низкий)
Оба пути защищены scan_mutex. Watchdog silence не поддерживает
предложенную гонку как единственное объяснение.
falsified if: локальное дерево и trace показывают ту же сериализацию,
DONE обработан после возврата add_scan/установки request. Если DONE не
достигает handler — это H3, не C.

### H8. Прерывистый RF/аппаратный или AP-specific отказ (низкий)
Положительный stock исключает постоянный дефект; не исключает
интермиттирующий. Не лечить записью EFS.
falsified if: воспроизводимый A/B RAM vs Android при неизменном AP и
положительном Android после RAM, а единственное userspace изменение
стабильно исправляет RAM. Для конкретного AP: два собственных AP и
положительные RF-контроли снижают вероятность AP-specific.

## 4. Preflight, правила и инструменты

На хосте зафиксировать локальный source commit и SHA256:
~~~sh
K=/mnt/external/Hermes/m6/fiiokernel
S="$K/drivers/net/wireless/scsc"
test -d "$S" || exit 1
git -C "$K" rev-parse HEAD || true
sha256sum "$S"/{cfg80211_ops,mlme,netif,mgt,sap_mlme,rx,dev,hip4,hip4_sampler,debug}.c
grep -nE 'slsi_scan\(|slsi_mlme_add_scan\(|Nothing to be done|scan_req = request|slsi_vif_activated|slsi_scan_ind_timeout_handle|MLME_SCAN_DONE_IND|MLME_ADD_VIF' "$S"/*.c
grep -nE 'NL80211_ATTR_SCAN_(SSIDS|FREQUENCIES)|NL80211_ATTR_KEY_DATA' "$K/include/uapi/linux/nl80211.h"
grep -nE '^#define (MLME_(ADD_SCAN|SCAN|ADD_VIF|CONNECT|DEL_VIF)_(REQ|CFM|IND)|FAPI_RESULTCODE_SUCCESS)' "$S/fapi.h"
~~~
Первая команда sha256sum использует bash brace expansion (хост). На M6
используем POSIX sh. Если local tree не git — сохранить hashes и найденные
строки, сопоставить публичную версию с локальной. При расхождении числа
строк пересчитать по grep -n. Не строить модуль ядра или ядро для измерения.

На M6 (только через проверенную USB SSH с новым pinned key и boot guard):
~~~sh
umask 077
D=/run/m6-wifi-assoc
mkdir -p "$D"
cat /proc/sys/kernel/random/boot_id | tee "$D/boot-id"
uname -a > "$D/uname"
cat /proc/1/comm
cat /proc/mounts > "$D/mounts"
cat /proc/uptime
ip link show wlan0
ip addr show wlan0
ip route show
cat /sys/class/net/wlan0/ifindex
cat /sys/class/net/wlan0/flags
cat /sys/class/net/wlan0/operstate
ps > "$D/ps"
dmesg > "$D/before.dmesg"
cat /proc/interrupts > "$D/before.irq"
sha256sum "$D"/boot-id "$D"/uname "$D"/mounts "$D"/before.dmesg "$D"/before.irq > "$D/baseline.sha256"
command -v iw || true
command -v timeout || true
command -v udhcpc || true
ls -l /run/m6-wpa /var/run/wpa_supplicant 2>/dev/null || true
ls -l /dev/hip4* /dev/s5n2560* 2>/dev/null || true
~~~
Проверить вручную: PID1 BusyBox, текущий UUID RAM, stock system/data/efs
не rw (ext4 ro,noload/norecovery), /run RAM-backed, USB управление
не через wlan0, нет конкурирующего WPA, DHCP или BT scan. Если есть
неизвестный процесс/соединение или IPv4/route на wlan0, STOP: не убивать
чужие процессы и не сносить чужие маршруты. Не использовать dmesg -C.
Исходное состояние для опытов — WLAN UP, disconnected, без IPv4 и default
route через wlan0; если было DOWN, отдельно записать и откатить ifconfig
wlan0 down. SHA256 stage-бинарников/скриптов сверять на хосте и устройстве
(обычный binary-safe transfer, не Magisk PTY).

Контрольный AP: собственная видимая 2.4 GHz WPA2-PSK/CCMP сеть, 20 MHz,
фиксированный канал 1/6/11, без WPA3-only/PMF-required/hidden; записать
SSID/BSSID/freq и проверить вторым устройством. Можно использовать уже
проверенный AP без перенастройки. Для E4 — отдельный временный изолированный
open AP только если владелец может безопасно создать его, без доступа к
другим клиентам/интернету; не ослаблять основную сеть. Никаких чужих AP.
Если тестовый AP меняется, это отдельная переменная, проверить stock с ним.

Команды ниже предполагают iw, timeout (проверить синтаксис BusyBox;
при отсутствии использовать проверенный host-side bounded runner),
ip, awk, grep и dmesg. Не подменять отсутствующий iw старым wscan_nl.
Перед каждым шагом записать UUID, uptime, baseline SHA; после — dmesg,
IRQ, status, exit codes. Exit 124/137 или иной код timeout записать
отдельно от errno nl80211. Каждый шаг максимум 1–3 новых обратимых теста.
Никаких flash, reset GPIO, PMU writes, driver unbind, firmware injection,
калибровки с другой M6, записи в stock data/efs. При D-state, потере USB,
новом panic/recovery storm — остановить эксперименты; не слать команды
вслепую. Возврат к чистой RAM через уже проверенный владельцем boot path
(из Android adb reboot fastboot, подтвержденное fastboot enumeration,
SHA-verified fastboot stage/boot hw9), не flash. Сохранять raw evidence
локально до очистки; в repo только sanitized receipts.

## 5. Эксперименты

### E1. Независимый scan observer + ровно один штатный active scan

Цель: отделить ACK от scan completion и cache. Не запускать WPA.
iw event должен стартовать до trigger. При наличии strace проверить
NETLINK_ADD_MEMBERSHIP (группа scan) и recvmsg; если listener не готов
или не показывает события на положительном контроле, negative невалиден.
Подготовленный iw должен поддерживать scan trigger/dump и event -t.
Проверить iw help до использования. Все команды в одном shell на устройстве:

~~~sh
D=/run/m6-wifi-assoc
(
  umask 077
  iw dev wlan0 info > "$D/e1.info"
  iw dev wlan0 link > "$D/e1.link"
  timeout 45 iw event -t > "$D/e1.events" 2>&1 &
  EP=$!
  trap 'kill "$EP" 2>/dev/null || :; wait "$EP" 2>/dev/null || :' EXIT
  sleep 1
  kill -0 "$EP" || exit 2
  cat /proc/uptime > "$D/e1.t0"
  cat /proc/interrupts > "$D/e1.irq0"
  timeout 10 iw dev wlan0 scan trigger > "$D/e1.trigger" 2>&1
  echo $? > "$D/e1.trigger.rc"
  sleep 32
  timeout 10 iw dev wlan0 scan dump > "$D/e1.dump" 2>&1
  echo $? > "$D/e1.dump.rc"
  cat /proc/interrupts > "$D/e1.irq1"
  dmesg > "$D/e1.dmesg"
  cat /proc/sys/kernel/random/boot_id > "$D/e1.boot"
)
grep -E 'scan|BSS|freq:|last seen' "$D"/e1.events "$D"/e1.dump
~~~
Ожидание: trigger rc=0, scan started / finished или aborted, BSS entries
и свежий BSSID контрольного AP. Не считать старый cache PASS. По умолчанию
iw scan trigger посылает wildcard active; сверить конкретную сборку или
strace. Если iw event завершился раньше, событийный вывод невалиден.
При пустом dump с rc=0 сохранить доказательство multipart DONE через
strace/probe. Проверить ACK и completion по отдельности.

Риск: один обычный scan, небольшой расход радио/CPU; timeout процесса
не отменяет kernel scan. Откат после сохранения evidence, при исходном
disconnected UP (сбрасывает scan и возвращает UP; не восстанавливает
внутренний initial_scan bit): 
~~~sh
sh -c 'ifconfig wlan0 down && ifconfig wlan0 up'
~~~
Если down/up не возвращается штатно, не повторять; свежая RAM boot.
Для A/B первого скана нужен именно новый boot или доказанный последний
netdev close/open; не выдавать down/up за эквивалент любого stock состояния.

Развилка: свежий BSS -> E5 (или E4 только для диагностики VIF). Если BSS
нет/нет завершения -> E2. Если trigger -EBUSY -> записать outstanding
request, не повторять немедленно; E2 на свежей RAM. Если -EIO -> CFM/error
ветка E2. Не менять сразу HCF/country/PSK.

### E2. FAPI traffic в HIP4 sampler + повтор одного scan (при отсутствии
доступного sampler — E2b)

[hip4_sampler.c:34–70,159–216,219–310,419–489](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/drivers/net/wireless/scsc/hip4_sampler.c#L34):
runtime bool hip4_sampler_enable, sample_fapi, streaming/offline FIFO.
[hip4_sampler.h:14–16,98–109](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/drivers/net/wireless/scsc/hip4_sampler.h#L14)
0x20 CTRL TX, 0x21 CTRL RX, младшие 16 бит — signal ID.
[hip4.c:924–978,1446–1480](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/drivers/net/wireless/scsc/hip4.c#L924):
семплирование RX control и TX control. Формат packed record:
u32 record_num (верхние биты IRQ flags), ktime_t timestamp, u32 record.
Для соответствующего 64-bit little-endian ядра ожидается 16 bytes;
проверить layout локального исходника. **Sampler содержит IDs, не полный
FAPI payload, поэтому CFM result_code, scan_id и MAC из него не извлечь.**
Если нужен payload — E2b.

Найти именно текущий sysfs parameter и char node. Если несколько модулей
или несколько radio devices — сопоставить sysfs major/minor, не выбирать
наугад; ниже ожидаемый stock путь:
~~~sh
find /sys/module -name hip4_sampler_enable
find /sys/module -name hip4_sampler_sample_fapi
ls -l /dev/hip4* 2>/dev/null
~~~
Следующий блок применять только если пути подтверждены и sample_fapi=Y.
Предпочтение offline node /dev/hip4_0_sam_off; для нескольких nodes
использовать подтвержденный minor. FIFO read разрушающий (только логи);
если там есть ценные старые записи, сохранить их отдельно перед опытом.
Сохраняем enable, в trap возвращаем его; не трогаем fifo_len.
~~~sh
D=/run/m6-wifi-assoc
P=/sys/module/scsc_wlan/parameters/hip4_sampler_enable
F=/sys/module/scsc_wlan/parameters/hip4_sampler_sample_fapi
N=/dev/hip4_0_sam_off
(
  set -e
  test -c "$N" && test -w "$P" && test "$(cat "$F")" = Y
  cat "$P" > "$D/e2.enable.before"
  trap 'cat "$D/e2.enable.before" > "$P"' EXIT
  echo Y > "$P"
  test "$(cat "$P")" = Y
  timeout 3 dd if="$N" of="$D/e2.pre.bin" bs=4096 count=1024 2>"$D/e2.pre.err" || :
  timeout 45 iw event -t > "$D/e2.events" 2>&1 &
  EP=$!
  trap 'kill "$EP" 2>/dev/null || :; wait "$EP" 2>/dev/null || :; cat "$D/e2.enable.before" > "$P"' EXIT
  sleep 1
  kill -0 "$EP"
  cat /proc/uptime > "$D/e2.t0"
  timeout 10 iw dev wlan0 scan trigger > "$D/e2.trigger" 2>&1 && echo 0 > "$D/e2.rc" || echo $? > "$D/e2.rc"
  sleep 32
  timeout 3 dd if="$N" of="$D/e2.hip.bin" bs=4096 count=1024 2>"$D/e2.hip.err" || :
  timeout 10 iw dev wlan0 scan dump > "$D/e2.dump" 2>&1 || :
  dmesg > "$D/e2.dmesg"
  sha256sum "$D"/e2*.bin > "$D/e2.sha256"
)
~~~
Если параметр находится в другом module — подставить подтвержденный путь.
Offline FIFO ограничен по размеру; cap 4 MiB, возможно wrap/drop. Если
префикс, разрывы record_num или overflow мешают сравнению, один повтор с
streaming reader (только после проверки open/read/poll в локальном
hip4_sampler.c; не запускать параллельных readers). Если node отсутствует,
не mknod на guessed numbers; допустим только sysfs major:minor + временный
RAM node с проверенным ABI, иначе E2b.

На хосте после transfer + SHA verify (Python 3, только если ABI = 16 B LE):
~~~python
import struct, sys, re
from pathlib import Path
raw = Path(sys.argv[1]).read_bytes()
hdr = Path(sys.argv[2]).read_text()
names = {}
for n, v in re.findall(r'^#define\s+(MLME_\w+)\s+(0x[0-9a-fA-F]+)\b', hdr, re.M):
    names[int(v, 16)] = n
assert len(raw) % 16 == 0, "truncated or wrong sampler ABI"
prev = None
for num, ts, rec in struct.iter_unpack("<IqI", raw):
    i = num & 0x3fffffff
    if prev is not None and i != (prev + 1) & 0x3fffffff:
        print("GAP", prev, i)
    prev = i
    typ, sig = rec >> 24, rec & 0xffff
    if typ in (0x20, 0x21):
        print(i, ts, "TX" if typ == 0x20 else "RX",
              hex(sig), names.get(sig, "unknown"))
~~~
Не считать timestamp абсолютным wall clock; коррелировать по порядку,
uptime и изолированному запросу. Проверить mapping define по matching fapi.h;
если macro не plain hex, извлечь соответствующие значения из локального
header и проверить вручную. Пустой FIFO без positive control sampling
ничего не доказывает.

Ожидание/ветвление:
- TX ADD_SCAN отсутствует при ACK: verify sampler/control, затем E2b
  return values; возможна иная binary ветка.
- TX ADD_SCAN, RX CFM, RX DONE, no IND: H2, E3.
- TX ADD_SCAN, RX CFM, RX IND/DONE, но пустой GET_SCAN: H3, E2b.
- TX ADD_SCAN, CFM нет: смотреть transport/waiter и реальный trigger errno;
  корректный ACK требует объяснить это расхождение (IDs/loss/версия).
- TX ADD_SCAN, RX CFM, DONE нет: E2b watchdog/worker, не объявлять
  positive return. CFM presence != CFM success.
Риск: RAM FIFO, дополнительная нагрузка, влияние на timing, возможное
переполнение; raw logs private. Откат instrumentation одной командой:
~~~sh
cat /run/m6-wifi-assoc/e2.enable.before > /sys/module/scsc_wlan/parameters/hip4_sampler_enable
~~~
При ином module путь заменить; scan rollback как E1. Если только
enable=N до опыта, вернуть N, не менять чужой активный sampler.

### E2b. Только по ветке E2: локализовать host RX / return value

Сначала пассивно проверить существующую instrumentation (не монтировать
debugfs поверх существующего mount, не трогать глобальную tracing session):
~~~sh
T=/sys/kernel/debug/tracing
test -d "$T" && {
  grep -E '(^cfg80211:.*scan|^cfg80211:.*bss|^workqueue:)' "$T/available_events"
  grep -E '^(slsi_scan|slsi_mlme_add_scan|slsi_rx_scan_ind|slsi_rx_scan_done_ind|slsi_scan_complete|slsi_scan_ind_timeout_handle|slsi_rx_scan_pass_to_cfg80211|slsi_vif_activated|slsi_mlme_add_vif|cfg80211_scan_done)([[:space:]]|$)' "$T/available_filter_functions"
  ls -ld "$T/instances" "$T/kprobe_events" 2>/dev/null
}
grep -E ' (slsi_scan|slsi_mlme_add_scan|slsi_rx_scan_done_ind|slsi_vif_activated)$' /proc/kallsyms
~~~
Если debugfs отсутствует и поддерживается, отдельный шаг mount -t debugfs
debugfs /sys/kernel/debug, rollback umount /sys/kernel/debug **только если
смонтировали сами**. Если нет ftrace/kprobes — не пытаться пересобрать ядро.
Использовать только отдельный trace instance, если он поддерживается и
доступны нужные tracepoints, иначе отдельный согласованный план для
глобального tracer; отсутствие instrumentation фиксировать как limitation.

Пример одного штатного scan с уже существующим cfg80211_scan_done event:
~~~sh
D=/run/m6-wifi-assoc
T=/sys/kernel/debug/tracing
I="$T/instances/m6wifi"
(
  set -e
  test -d "$T/instances" && test ! -e "$I"
  mkdir "$I"
  trap 'echo 0 > "$I/tracing_on"; rmdir "$I"' EXIT
  test -w "$I/events/cfg80211/cfg80211_scan_done/enable"
  echo 0 > "$I/tracing_on"
  echo 1 > "$I/events/cfg80211/cfg80211_scan_done/enable"
  echo 1 > "$I/tracing_on"
  timeout 10 iw dev wlan0 scan trigger > "$D/e2b.trigger" 2>&1 || :
  sleep 32
  echo 0 > "$I/tracing_on"
  cat "$I/trace" > "$D/e2b.trace"
  dmesg > "$D/e2b.dmesg"
)
~~~
Если доступен function tracer в instance, вместо event-only run выбрать
строго перечисленные существующие функции из списка выше и добавить
rdev_scan, sap_mlme_rx_handler, slsi_rx_blocking_signals, cfg80211_inform_bss_frame
(только реальные symbols). Не включать весь function graph.
Если нужна проверка A, на ядре с CONFIG_KPROBE_EVENTS допустим отдельный
ограниченный kretprobe: проверить поддержку синтаксиса $retval, отсутствие
имен событий и согласовать эксклюзивное изменение глобального
kprobe_events. Пример регистрации (только если эти preconditions выполнены):
~~~sh
T=/sys/kernel/debug/tracing
test -w "$T/kprobe_events" || exit 1
grep -q 'm6wifi/addscan_ret' "$T/kprobe_events" && exit 1
echo 'r:m6wifi/addscan_ret slsi_mlme_add_scan ret=$retval:s32' >> "$T/kprobe_events"
~~~
В созданном instance включить events/m6wifi/addscan_ret/enable вместо
cfg80211 tracepoint, записать один scan, disable и удалить instance.
Rollback регистрации (после отключения event во всех собственных readers):
~~~sh
echo '-:m6wifi/addscan_ret' >> /sys/kernel/debug/tracing/kprobe_events
~~~
Если регистрация отклонена, не угадывать addresses/offsets.
При успешной регистрации гарантировать cleanup trap на весь run, даже при
ошибке mkdir/trace enable; глобальные events других пользователей не
изменять. Аналогично отдельным тестом можно измерить return
slsi_mlme_add_vif или slsi_vif_activated в E4. Trace entry не доказывает
успешный return. Синтаксис зависит от vendor build; E2b optional.

Альтернатива для payload: [udi.c:25–29,419–442](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/drivers/net/wireless/scsc/udi.c#L25)
описаны s5n2560udi char devices и UNIFI_SET_UDI_ENABLE. Если реально доступен
штатный read-only log collector или написан минимальный userspace reader,
сверить точный ioctl ABI в local headers. Только open, enable logging
(int pointer как в source), poll/read, disable, close. Никаких write()
FAPI frames, MIB SET, test mode, injection. Запись collector отфильтровать
до MLME IDs/result/scan_id; сырые ключи и кадры не публиковать. Не брать
ioctl numbers из чужой версии. Это fallback с отдельным review, не
обязательный новый инструмент, если sampler и trace уже локализовали fault.

Ожидание: CFM/result и DONE/handler/cfg80211 event коррелируют; если
cfg80211_scan_done вызывается, а listener пуст — H1/notification worker.
Если scan IND есть, но cfg80211_inform_bss_frame не вызван — H3, читать
channel mapping/cache; если workqueue не исполняется — собрать bounded
workqueue trace и /proc/task stacks только соответствующих workers.
Риск tracing overhead и timing perturbation; не включать одновременно
verbose debug + весь tracer + sampler. Откат instance и kretprobe описан;
для scan — E1. Если trace не поддерживается, это blocker observability,
а не доказательство отсутствия вызова.

### E3. Разделить initial/full и RF scan semantics (только при H2)

Первый и второй scan на одном AP, одинаковые attrs и состояние, без
перезапуска сервиса. В идеале E1/E2 уже дают эту пару, не повторять.
Если first fails, second succeeds, повторить именно first/second на
свежем boot, source initial_scan=false после первого вызова.
При необходимости один directed scan на известной частоте вместо
wildcard/full — это составная проверка RF policy (не приписывать результат
одному из двух факторов без дополнительного A/B).

~~~sh
D=/run/m6-wifi-assoc
# Пример для собственного AP на канале 6; заменить на реально измеренное.
FREQ=2437
SSID='M6-test'
timeout 45 iw event -t > "$D/e3.events" 2>&1 &
EP=$!
sleep 1
if kill -0 "$EP"; then
  timeout 10 iw dev wlan0 scan trigger freq "$FREQ" ssid "$SSID" > "$D/e3.trigger" 2>&1
  echo $? > "$D/e3.rc"
  sleep 32
  timeout 10 iw dev wlan0 scan dump > "$D/e3.dump" 2>&1
  echo $? > "$D/e3.dump.rc"
fi
kill "$EP" 2>/dev/null || :
wait "$EP" 2>/dev/null || :
dmesg > "$D/e3.dmesg"
~~~
Порядок attrs проверить iw help; при unsupported syntax не делать
подстановку случайных vendor commands. Если directed succeeds — затем
одна проверка wildcard с той же freq для отделения SSID от channel policy,
и остановиться. Если есть host monitor NIC, на собственной сети можно
одновременно подтвердить beacon/probe response на фиксированном канале
и кадры M6; положительный capture другого клиента обязателен, иначе
отсутствие probe не доказывает отсутствие TX. Passive scan не должен
генерировать probe request. Не перестраивать AP, если он уже контрольный.

Ожидание: fresh BSS / RX IND либо reproducible empty с CFM/DONE.
Риск: только обычный scan; capture может содержать соседние BSSID,
не публиковать. Откат E1; если создан временный AP — выключить его
штатной командой владельца, не трогать основной AP.

### E4. Проверка STA VIF без полноценного supplicant (не обязательный
предшественник скана)

Сначала read-only:
~~~sh
iw dev wlan0 info
iw dev wlan0 link
iw phy phy0 info
~~~
Проверить type managed, IFINDEX/phy, поддерживаемый connect.
IFF_UP / managed / NO-CARRIER не показывают внутренний activated.
Публичная таблица .connect, не .auth; не посылать standalone AUTHENTICATE.
Если type не managed и нет активного соединения, отдельно зафиксировать
старый тип и сменить штатным iw dev wlan0 set type managed на DOWN
интерфейсе, затем UP; откат вернуть исходный type через down/set/up.
Если type уже managed, не менять его. Это не ADD_VIF.

Для проверки создания firmware VIF использовать один штатный CONNECT
на собственный временный **open** AP, известный BSSID/freq, с sampler
или kretprobe из E2b. Не подключаться без WPA к основной WPA2 сети.
Если нет изолированного open AP или iw connect недоступен — пропустить
E4 и использовать E5; отсутствующий standalone activation API не blocker.

~~~sh
D=/run/m6-wifi-assoc
# Примерные значения: заменить на фактические данные своего open AP.
SSID='M6-open-test'
FREQ=2437
BSSID='02:00:00:00:00:01'
(
  trap 'timeout 5 iw dev wlan0 disconnect >/dev/null 2>&1 || :' EXIT
  timeout 25 iw event -t > "$D/e4.events" 2>&1 &
  EP=$!
  trap 'kill "$EP" 2>/dev/null || :; wait "$EP" 2>/dev/null || :; timeout 5 iw dev wlan0 disconnect >/dev/null 2>&1 || :' EXIT
  sleep 1
  kill -0 "$EP" || exit 2
  timeout 15 iw dev wlan0 connect "$SSID" "$FREQ" "$BSSID" > "$D/e4.connect" 2>&1
  echo $? > "$D/e4.rc"
  sleep 5
  iw dev wlan0 link > "$D/e4.link"
  dmesg > "$D/e4.dmesg"
)
~~~
Не считать пример BSSID действительным; заменить обязательно.
Explicit BSSID+freq дает публичному slsi_connect шанс пройти отсутствие
cache BSS, но cfg80211/core может отказать раньше или FW потребовать
BSS; при -ENOENT без ADD_VIF это **не опровержение** возможности
активации и не повод инжектировать fake BSS.
Искомая последовательность: slsi_connect -> ADD_VIF_REQ -> ADD_VIF_CFM
SUCCESS -> slsi_vif_activated return 0 -> REGISTER_ACTION_FRAME ->
CONNECT_REQ/CFM -> CONNECT_IND. Если sampler показывает только IDs,
не выдавать CFM за SUCCESS; return=0 или последующий CONNECT_REQ
подтверждает прохождение проверок matching driver. Для exact activated
бит нужен поддерживаемый read-only state interface или trace return
с совпавшим source, не чтение /dev/mem. Не придумывать sysfs node.
Положительный CONNECT_IND и iw link Connected доказывают open association,
но **не** WPA2. При отказе CONNECT после успешного ADD_VIF искать
result_code/association, не scan activation.

Риск: передача обычных management frames и временное соединение с
изолированным AP, без DHCP и IP; возможен stuck connect. Откат:
~~~sh
timeout 5 iw dev wlan0 disconnect
~~~
Если pending/failed и disconnect не завершает состояние, после evidence
однократно E1 down/up; при wedge свежий boot. Не сохранять открытый
association как production workaround.

### E5. Vendor WPA v2.6 с пустым профилем (только если H1–H4 не дали
ясного результата или нужен production path)

Это полноценный процесс, но без сети, PSK, framework и DHCP; сравнить
штатную initialization последовательность и scan. Если E1 уже дал BSS,
можно сразу E6. Не использовать существующий m6-wifi.sh start вслепую:
он использует общий /var/run/wpa_supplicant и прежние stale sockets.
Выбираем уникальный private control directory и отдельный wpa_cli.
wpa-command в проекте hardcodes default path, -p игнорирует. Если нет
совместимого wpa_cli, stage/verify его на хосте или написать UNIX datagram
client с explicit path и deadline; не использовать symlink к чужому socket.

На M6 (предполагается staging /run/m6-wpa и проверенный wpa_cli в PATH):
~~~sh
D=/run/m6-wifi-assoc
R=/run/m6-wpa
W="$D/wpa-empty"
test ! -e "$W" || exit 1
mkdir -m 700 "$W" "$W/ctrl"
chown 1010:1010 "$W" "$W/ctrl"
printf 'ctrl_interface=%s/ctrl\nupdate_config=0\nap_scan=1\np2p_disabled=1\n' "$W" > "$W/wpa.conf"
chown 1010:1010 "$W/wpa.conf"
chmod 600 "$W/wpa.conf"
export LD_LIBRARY_PATH="$R"
"$R/wpa_supplicant" -Dnl80211 -iwlan0 -c"$W/wpa.conf" -dd > "$D/e5.wpa.log" 2>&1 &
WP=$!
printf '%s\n' "$WP" > "$D/e5.pid"
~~~
При отсутствии поддержки p2p_disabled в vendor build config parser
выдаст ошибку: сохранить, удалить **только эту строку в новом RAM
профиле** и сделать один retry после остановки своего PID.
Команды выполнять в том же shell, не выходить до cleanup:
~~~sh
(
  trap 'timeout 5 wpa_cli -p "$W/ctrl" -i wlan0 terminate >/dev/null 2>&1 || :; kill "$WP" 2>/dev/null || :; wait "$WP" 2>/dev/null || :' EXIT
  i=0
  while [ "$i" -lt 15 ]; do
    timeout 2 wpa_cli -p "$W/ctrl" -i wlan0 ping 2>/dev/null | grep -qx PONG && break
    kill -0 "$WP" || exit 2
    i=$((i+1))
    sleep 1
  done
  test "$i" -lt 15 || exit 3
  timeout 45 iw event -t > "$D/e5.events" 2>&1 &
  EP=$!
  trap 'kill "$EP" 2>/dev/null || :; wait "$EP" 2>/dev/null || :; timeout 5 wpa_cli -p "$W/ctrl" -i wlan0 terminate >/dev/null 2>&1 || :; kill "$WP" 2>/dev/null || :' EXIT
  sleep 1
  timeout 5 wpa_cli -p "$W/ctrl" -i wlan0 scan > "$D/e5.scan"
  sleep 32
  timeout 5 wpa_cli -p "$W/ctrl" -i wlan0 scan_results > "$D/e5.results"
  timeout 5 wpa_cli -p "$W/ctrl" -i wlan0 status > "$D/e5.status"
  timeout 10 iw dev wlan0 scan dump > "$D/e5.dump" 2>&1 || :
  dmesg > "$D/e5.dmesg"
)
wait "$WP" 2>/dev/null || :
~~~
Не добавлять -K (ключи). Если Bionic wpa_cli требует отдельный linker/
library path, использовать уже проверенную staging closure. Для запуска
от uid 1010 доступ к parent D должен быть разрешен: D создан 0700 в
preflight, поэтому **перед стартом** сохранить mode и установить 0711
на D, только traversal, не read; W остается 0700 uid 1010. После завершения
вернуть исходный mode (0700 при данном preflight). Не переносить данные
на stock /data. Если vendor игнорирует custom ctrl_interface и пытается
default socket — STOP, не удалять /var/run чужих processes.

Ожидание: PONG, scan response OK, event + свежий BSS. Если только WPA
работает, сравнить nl80211 init commands и FAPI с E1; driver initialization,
set interface/IE/vendor command — реальные кандидаты, но ни один не
считать причиной без A/B. Если WPA тоже пуст, не тратить время на PSK
переборы. Если vendor WPA сам запускает авто scan, учитывать в timeline.
Риск: временный process/UID drop, stale socket, дополнительный scan;
контролировать ownership и PID start time. Откат в том же shell:
~~~sh
sh -c 'timeout 5 wpa_cli -p /run/m6-wifi-assoc/wpa-empty/ctrl -i wlan0 terminate || :; chmod 700 /run/m6-wifi-assoc'
~~~
При no PONG использовать только сохраненный и проверенный собственный
PID (не killall), затем удалить лишь созданный W после остановки и
архивирования non-secret receipts. Не публиковать debug log целиком.
Если E5 был успешен, E6 на свежем boot с production WPA.

### E6. WPA2 association (после свежих BSS или подтвержденного CONNECT
путь; одна попытка на известном AP)

Использовать собственный AP с WPA2-PSK/CCMP. Credentials только локально
в RAM, не echo PSK в terminal, не shell history, не repo, не -K, не
wpa_cli set_network с секретом в argv. Владелец готовит private RAM
профиль на хосте с umask 077, переносит по USB SSH. Если применяет
wpa_passphrase, читает passphrase из stdin и удаляет комментарий
#psk=...; hex PSK тоже secret. Не использовать чужой профиль.
Пример структуры (не буквальный файл с рабочими секретами):
~~~ini
ctrl_interface=/var/run/wpa_supplicant
update_config=0
ap_scan=1
network={
    ssid="M6-test"
    key_mgmt=WPA-PSK
    proto=RSN
    pairwise=CCMP
    psk=REPLACE_WITH_PRIVATE_64_HEX_PSK
}
~~~
Не pin BSSID/scan_freq в первом WPA attempt, если AP уже видим; при
необходимости один explicit BSSID/freq как отдельный эксперимент.
До запуска проверить отсутствие чужих sockets/PID. Использовать
существующий m6-wifi.sh start только если actual installed path
подтвержден, config и helper проверены, /run/m6-wpa/state/wpa.conf
owner 1010, mode 600. m6-wifi.sh находится в репозитории
player/boards/fiio_m6/boot/m6-wifi.sh; на устройстве путь обнаружить
command -v m6-wifi.sh либо find /run /usr /etc -name m6-wifi.sh,
если отсутствует — stage в RAM. Не предполагать /usr/bin путь.

~~~sh
D=/run/m6-wifi-assoc
R=/run/m6-wpa
WIFI="$(command -v m6-wifi.sh)" || exit 2
test -f "$R/state/wpa.conf" || exit 2
timeout 25 "$WIFI" start > "$D/e6.start" 2>&1
echo $? > "$D/e6.start.rc"
i=0
while [ "$i" -lt 15 ]; do
  timeout 3 "$WIFI" status > "$D/e6.status" 2>&1 || :
  grep -qx 'wpa_state=COMPLETED' "$D/e6.status" && break
  i=$((i+1))
  sleep 2
done
iw dev wlan0 link > "$D/e6.link"
dmesg > "$D/e6.dmesg"
~~~
Если helper не работает, E5 controlled foreground + private config
(с правильным ctrl_interface). Не запускать второй supplicant параллельно.
Для доказательства four-way collect bounded private WPA log или собственный
AP hostapd log: успешное EAPOL 4-way completion / PTK negotiation,
CTRL-EVENT-CONNECTED, key_mgmt=WPA2-PSK (в конкретной версии формат
может отличаться), pairwise_cipher=CCMP, wpa_state=COMPLETED.
iw link Connected + carrier сами по себе не PASS. WPA COMPLETE
на новом соединении без PMK cache плюс успешный AP log предпочтительны.
Если association rejects, зафиксировать IEEE reason/status отдельно от
FAPI result; 32780=HOST_REQUEST_FAILED не означает PHY calibration.
Если association OK, но 4-way fails — проверять PSK, RSN/PMF, EAPOL RX/TX
и key installation; не возвращаться к scan без новой причины.
Риск: обычная STA association, секреты в RAM, возможный stale daemon.
Откат: timeout 5 "$WIFI" stop (только собственный процесс); проверить
PID исчез и iw link disconnected, при необходимости один штатный
iw disconnect. Удалить частный RAM профиль после сохранения
нечувствительных receipts, не менять stock файлы.

### E7. DHCP + gateway (только после E6 COMPLETE)

Не запускать udhcpc без контроля script — стандартный hook может менять
default route/DNS и управление USB. Использовать существующий проектный
DHCP wrapper, только если его hooks проверены; иначе минимальный RAM
hook ниже. Исходное состояние без IPv4 и wlan0 route, DHCP AP собственный.
Оставить USB default route и DNS нетронутыми; для acceptance достаточно
адреса, connected route и reachability gateway. Если нужен internet
default route, это отдельный опыт после PASS.

На устройстве:
~~~sh
D=/run/m6-wifi-assoc
cat > "$D/dhcp-hook" <<'SH'
#!/bin/sh
set -eu
[ "$interface" = wlan0 ] || exit 2
D=/run/m6-wifi-assoc
case "$1" in
  bound|renew)
    # BusyBox udhcpc normally provides subnet as dotted netmask.
    # Convert contiguous IPv4 netmask to prefix; reject invalid masks.
    prefix=$(printf '%s\n' "$subnet" | awk -F. '
      NF!=4 {exit 1}
      {p=0; ended=0; for(i=1;i<=4;i++) {
         if($i !~ /^[0-9]+$/ || $i>255) exit 1
         v=$i+0; for(b=128;b>=1;b/=2) {
           if(v>=b) {if(ended) exit 1; p++; v-=b}
           else ended=1
         }
       } print p}')
    [ -n "$prefix" ] || exit 3
    printf '%s/%s\n' "$ip" "$prefix" > "$D/e7.addr"
    printf '%s\n' "$router" | awk '{print $1}' > "$D/e7.gw"
    ip addr add "$ip/$prefix" dev wlan0
    ;;
  deconfig|nak|leasefail) : ;;
esac
SH
chmod 700 "$D/dhcp-hook"
sha256sum "$D/dhcp-hook" > "$D/dhcp-hook.sha256"
timeout 25 udhcpc -i wlan0 -f -n -q -t 3 -T 3 -s "$D/dhcp-hook" > "$D/e7.dhcp" 2>&1
echo $? > "$D/e7.rc"
ip -4 addr show dev wlan0 > "$D/e7.ip"
ip route show > "$D/e7.routes"
GW="$(cat "$D/e7.gw" 2>/dev/null)" || exit 2
test -n "$GW" || exit 2
ip route get "$GW" > "$D/e7.route-get"
ping -I wlan0 -c 3 -W 2 "$GW" > "$D/e7.ping" 2>&1
echo $? > "$D/e7.ping.rc"
~~~
Verify BusyBox udhcpc -q script behavior and subnet env on this build;
hook supports only a contiguous netmask and first lease, no production
renewal. If missing subnet/router, fail rather than invent config.
Before ping verify route get selects wlan0 and source DHCP IP; if
overlapping USB subnet, use distinct AP subnet, not replace USB route.
If gateway filters ICMP, prove reachability via ARP/neigh + a known
gateway service in a separately documented test, or use controlled AP
that responds to ping. Record DHCP ACK/bound, address, gateway and
ping result, compare with AP leases. IPv4 address alone insufficient.
Risk: temporary IP, connected route, possible subnet conflict; script
does not install default route or touch resolv.conf. One-command rollback
of address (automatically removes its connected route; no other IPs flush):
~~~sh
sh -c 'A=$(cat /run/m6-wifi-assoc/e7.addr) && ip addr del "$A" dev wlan0'
~~~
Then E6 stop as part of whole session cleanup. DHCP lease expires at AP;
-q exits, no persistent daemon. If udhcpc or hook fails after writing
receipt but before addr add, verify state before rollback.
For production use the existing wifi_dhcp implementation only after
acceptance, verify renew/deconfig logic in separate plan.

### E8. Differential stock/RAM only if E1–E7 did not localize a fix

One positive stock control, one matching RAM trace, at most one
reproduction of the **first** observed legitimate command difference.
Same AP, freq, position, radio state, no Bluetooth changes unless BT
is the single tested variable. Stock partitions never remounted rw.
Prefer existing positive trace; if need fresh capture, use Android
normal read-only diagnostics (dmesg, dumpsys wifi, ip link/route,
wpa status if available, AP hostapd timestamps). A normal disconnect/
reconnect via UI only with owner approval because Android may persist
network state. No edits to stock config/calibration and no unknown
vendor ioctls. Collect:
~~~sh
# Android via existing authorized ADB; outputs private, no secret config dump.
adb shell cat /proc/sys/kernel/random/boot_id
adb shell ip link show wlan0
adb shell ip route show
adb shell dumpsys wifi > stock-wifi-private.txt
adb shell dmesg > stock-dmesg-private.txt
~~~
dmesg may require the already verified read-only root path; no binary
transfer through Magisk PTY. Stock state is not a RAM test. Return via
verified adb reboot fastboot -> fastboot enumeration -> SHA-verified
RAM image stage/boot. Capture exact FAPI scan IDs sequence, initial vs
full, service users/refcount, WLAN start, scan flags and legitimate
vendor commands on stock if observable. Compare with E2, preserving
ordered times. If stock capture unavailable, mark observability limit,
not missing handshake. A genuine difference may justify a single
userspace reimplementation with exact ABI from local source;
do not guess private commands. If only first open order differs, test
delayed WLAN open as in previous plan using RAM init script variation
only after checking no USB/clock dependency. Back up original RAM
artifact, SHA256 both images; rollback boot original verified hw9.

## 6. Уже исключено — не повторять

- Regulatory domain как причина «все каналы выключены», CRDA hunt,
  regulatory DB patch, forced country, 5 GHz/DFS tuning, channel 14.
  Это не исключает конкретный FW channel policy; E3 проверяет только
  measured scan semantics на разрешенном 2.4 GHz канале.
- WEXT / iwconfig / iwlist scan / -Dwext; SIOCSIWSCAN возвращает EINVAL.
  ifconfig UP остается допустимым административным ioctl.
- Мертвое firmware, frozen HIP из-за неизменного idle IRQ, «service
  никогда не стартует», отсутствие carrier как признак netdev DOWN,
  debug level hex, отсутствие DBG3 как доказательство отсутствия вызова.
- Форма attrs как причина отклонения **уже ACKed** запроса: не повторять
  permutation tests. Исправление published probe и измерение active vs
  passive/observer — иной вопрос, конкретный найденный дефект.
- Положительный return как установленный факт, STA ADD_VIF перед
  обычным scan как обязательство, standalone AUTHENTICATE/ACTIVATE.
- Копирование optional localmib/platform.txt/mac.txt, localmib_dbg_ena.hcf
  вместо штатного HCF, random firmware suffix, RF test mode. Основной
  HCF уже совпадал со stock; при новой несовместимости проверять hashes,
  а не подменять calibration. Запрещены cross-device inputs.
- Расшифровка 0x801A как доказанный PHY defect; 0xC031/0x0053 как fatal.
  Stock positive trace опровергает эти причинные трактовки.
- Kernel rebuild/patch, flash, GPIO/PMU/reset/unbind, /dev/mem, raw FAPI
  writes. Даже если диагностика заканчивается blocker, не обходить правила.

## 7. Abandon order / decision tree

1. Сразу бросить B как обязательный pre-scan ACTIVATE и AUTHENTICATE,
   A как установленный positive return, C как простую race, D как
   обязательный внешний MM_START. Вернуть их только при matching runtime
   доказательстве/локальном diff.
2. Бросить старый hand-coded probe после независимого iw; если iw и
   исправленный observer согласны, больше не экспериментировать с attrs.
3. Если fresh BSS получен, бросить scan/RF hunt и перейти к E6/E7.
   Если WPA2 COMPLETE — бросить MLME hunt и проверять DHCP.
4. Если CFM+DONE без IND и E3 не дает BSS, бросить повторные wildcard
   scans. Один bounded stock-vs-RAM comparison E8, один тест конкретной
   найденной vendor/boot delta. Не перебирать firmware/MIB.
5. Если IND/DONE в HIP, а cfg80211 cache пуст, бросить AP/password/RF
   speculation; искать SAP routing, blocking signals, scan_complete,
   channel conversion и cache, пока trace локализует расхождение.
6. Если нет доступного sampler, UDI log или ftrace, не строить
   неподдерживаемый instrumentation kernel. Использовать штатный iw/WPA
   и positive stock comparison; затем честно описать границу видимости.
7. Если stock также не проходит контроль на двух собственных AP, а
   положительный stock был ранее — искать intermittent/AP-specific,
   не объявлять unit permanently defective. Если stock positive, RAM
   стабильно fail при совпадении всех наблюдаемых входов, оформить
   blocker на точной границе (host RX/FW/unknown) и stop. Это доказывает
   неуспех проверенных способов при запрете kernel changes, а не
   математическую невозможность любой userspace реализации.

## 8. Acceptance и отчет владельца

PASS только два независимых свежих RAM boot UUID (не два retry одного
boot), одинаковый минимальный исправленный setup, unchanged stock
kernel/DTB, SHA-verified RAM artifact, system/data/efs protected.
Для каждого:
- boot UUID, kernel/build ID, uptime, hashes, AP channel и sanitized BSSID;
- scan trigger rc + multicast completion + fresh BSS (или документированный
  штатный direct CONNECT, если scan отдельно еще имеет defect; такой
  результат не объявлять полным исправлением scan);
- association status, WPA2 four-way доказательство, CCMP, COMPLETED;
- DHCP ACK/bound, valid IPv4, gateway route through wlan0, gateway reachable;
- cleanup/rollback status, USB still available, stock Android remains
  bootable. Если stock контроль после опыта нужен, выполнить штатную
  загрузку без flash, не смешивать boot UUID.
- отсутствие публикации PSK, EFS, private traces, полного MAC соседних AP.
  Сохранять SHA исходных логов локально, в LOG.md только sanitized receipt.

Рекомендуемый минимальный receipt:
~~~text
boot_id:
kernel:
artifact_sha256:
step:
preconditions:
single_change:
command_and_rc:
ack_seq_errno:
scan_start_done_aborted:
fresh_bss_count:
hip_tx_rx_ids:
cfm_result_if_observed:
scan_id_if_observed:
vif_activated_evidence:
wpa_state_and_fourway:
dhcp_gateway:
rollback:
remaining_unknown:
~~~
Никаких заявлений PASS по одному IRQ, ACK, PONG, NO-CARRIER,
отсутствующему WARN или наличию одного IP. Первый практический
приоритет: E1 -> E2 -> строго по ветке, а не прогнать весь список подряд.
