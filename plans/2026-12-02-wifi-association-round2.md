# FiiO M6 — Wi-Fi association, round 2: FAPI ID уже в sampler

Дата: 2026-12-02. База запроса: 87b14ebce030ac733f2780b8ef7b8849d39f0973.
Перед подготовкой main уже продвинулся до cb2692cf9787bbb4249f488ebded7bc1aeb3cae5
(новые hipsam2.c и docs/wifi-hip4-sampler-live.md); их учитываем, не редактируем.
Продолжение [round 1](2026-12-02-wifi-association.md), f002d54. Только план,
не выполненный ремонт. Сохраняются ограничения [plans/README.md](README.md).

## 0. Решение: не повторять диагностику отсутствующего CFM

**По опубликованному коду FAPI ID полностью восстановим из уже имеющегося
текстового лога, без нового чтения устройства.** Это не два 16-битных слова.
p3 и p4 — старший и младший **байты одного 16-битного ID**.

| Направление | p1 | p3:p4 | ID | Значение по fapi.h |
|---|---|---|---|---|
| TX | 20 | 20:05 | 0x2005 | MLME_ADD_SCAN_REQ |
| RX | 21 | 21:05 | 0x2105 | MLME_ADD_SCAN_CFM |
| RX | 21 | 23:00 | 0x2300 | MLME_SCAN_IND |
| RX | 21 | 23:01 | 0x2301 | MLME_SCAN_DONE_IND |

В [свежем отчёте](../docs/wifi-hip4-sampler-live.md) перечислены именно
эти сигналы: TX ADD_SCAN_REQ, RX ADD_SCAN_CFM, семь RX SCAN_IND
(n=81,172,293,579,1020,1136,1157), RX SCAN_DONE_IND (n=1458).
Отчёт противоречит сам себе в количестве RX: заявлено 8, но перечислено 9
(7 IND + DONE + CFM); n=6 повторяется для TX и CFM. Не исправлять числа
догадкой: поднять исходный текст/бинарник. Формат декодируется однозначно,
но количество, принадлежность одному scan_id и порядок TX/CFM требуют
проверки оригинала. Если локальные call sites совпадают, **радио уже
доставляет как минимум кандидаты на результаты скана в host HIP4**.
Это не доказательство валидности BSSID, payload или принятия результата
cfg80211. Не возвращаться к гипотезе мёртвого firmware на основании
прежних отрицательных наблюдений.

**Приоритет:** проверка локального source и старого raw log (0 RF опытов),
затем один scan с sampler + целевым MLME debug и независимым dump.
Если подтверждаются IND и пустой dump — локализовать обработку RX/кэша.
CONNECT — полезный независимый эксперимент после этого, но не первый
шаг и не обход отсутствующего PSK.

## 1. Доказано и границы доказательства

- По брифу, boot 14e37346: локальный UAPI KEY_DATA=7, SCAN_FREQS=44,
  SCAN_SSIDS=45, WIPHY_BANDS=22, BSS=47; исправлена multicast membership
  scan group=3 (динамическое значение этого boot). ACK seq=4001 err=0,
  TRIGGER_SCAN и NEW_SCAN_RESULTS, отдельный GET_SCAN DONE с bss=0.
  Старые выводы «scan не дошёл/завис» отозваны. Все 14 каналов не DISABLED;
  blanket-disabled regdomain не объясняет этот результат, но это не
  проверка каждой active-scan regulatory restriction. Не менять country.
- Прочитаны в проекте на указанном ref предыдущий план (включая E2/E2b/E4),
  plans/README.md, верх LOG.md и README.md; на cb2692c — новый отчёт,
  hipsam2.c, wscan_full.c, getscan.c. LOG/README содержат старые выводы,
  которые не заменяют свежие измерения и positive stock trace round 1.
- В wscan_full.c остались ограничения: первый nlmsghdr в datagram,
  отсутствуют matching sender/IFINDEX/ACK validation, join failure не
  фатален, ifindex fallback=2. getscan.c всё ещё hardcodes family=19,
  fallback=2, смотрит только первый nlmsghdr и не делает DONE обязательным
  для успешного exit. wscan_full.c ждёт около 40 s; если GET_SCAN запущен
  после выхода probe, это не обязательно немедленно после completion.
  Это не отменяет измерение, но перед доказательством «драйвер потерял
  все BSS» нужен независимый iw dump непосредственно после события.
- В публичном source FiiO нормальный slsi_scan синхронно ждёт ADD_SCAN_CFM
  до возврата ACK: cfg80211_ops.c:536–574 -> mlme.c:1446–1457.
  Нет CFM -> -EIO; result != SUCCESS -> -EINVAL, преобразованный
  caller в -EIO. Положительная ветка Nothing to be done существует,
  но в штатной ветке add_scan не найдено источника r>0. Поэтому matched
  ACK=0 + наблюдаемый RX 0x2105 — **сильное условное подтверждение
  принятого SUCCESS CFM**, если это тот же запрос и source соответствует
  binary. Сам sampler не хранит result_code; не выдавать inference за
  прочитанное поле. Также NEW_SCAN_RESULTS не обязательно доказывает
  именно firmware DONE (например, scan completion при CONNECT cleanup).
- Локальный fiiokernel на хосте и устройство консультанту недоступны.
  Номера ниже **проверены в публичном** [FiiOapp/FiiO_Kernel_Android_M6-M7-M9,
  master](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9),
  не выдаются за номера локального дерева или доказанный ABI #102.
  Сверка обязательна. Команды не выполнялись на M6.

## 2. Source map и декодирование (E0 — без RF)

Все номера относительны drivers/net/wireless/scsc/ в публичном source:

- [hip4.c:1442–1476](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/drivers/net/wireless/scsc/hip4.c#L1442):
  fapi_header = (struct fapi_signal_header *)skb->data;
  после успешного hip4_q_add_signal (1459), для ctrl_packet (1474):
  SCSC_HIP4_SAMPLER_SIGNAL_CTRLTX(minor, (fapi_header->id & 0xff00) >> 8, fapi_header->id & 0xff).
  TX означает enqueue в HIP4, а не RF-передачу или исполнение firmware.
  Прямой доступ к __le16 на little-endian Exynos даёт нужное число.
- [hip4.c:964–978](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/drivers/net/wireless/scsc/hip4.c#L964):
  id=fapi_get_sigid(skb); if (fapi_is_mlme(skb))
  SCSC_HIP4_SAMPLER_SIGNAL_CTRLRX(minor, (id & 0xff00) >> 8, id & 0xff).
  RX выполняется **до** slsi_hip_rx; отрицательный return последнего
  даёт Ctrl: Error detected slsi_hip_rx. Сам RX sampler не видит
  discarded frames до построения skb/этой точки, и не регистрирует весь SAP.
- [fapi.h:790–808,2550,2568](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/drivers/net/wireless/scsc/fapi.h#L790):
  первые два байта skb->data — __le16 id (REQ в памяти 05 20).
  Затем receiver_pid, sender_pid. fapi_get_sigid использует le16_to_cpu.
  Это не rt/len; header log wrapper не путать с FAPI skb.
  Defines: 606=0x2005, 646=0x2105, 690=0x2300, 691=0x2301;
  SUCCESS fapi.h:406 = 0x0000.
- [hip4_sampler.h:98–109](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/drivers/net/wireless/scsc/hip4_sampler.h#L98):
  несмотря на имена аргументов bytes16_h/bytes16_l, макрос передаёт
  tag,0,high,low. [hip4_sampler.c:34–38,175–195,205–209](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/drivers/net/wireless/scsc/hip4_sampler.c#L175):
  каждый param маскируется 0xff; packed u32,ktime_t,u32; id=record&0xffff;
  p2=0, старшие биты record_num — IRQ flags; sequence=num&0x3fffffff.
  Streaming FIFO при переполнении выставляет KFIFO_FULL, read возвращает
  EIO (289–293); непрерывность seq сама по себе не исключает потерь.
  Открытие сбрасывает счётчик (245–260), поэтому между opens n сравнивать
  нельзя. hipsam2.c выводит байты, но теряет timestamp, не маскирует n
  и игнорирует ошибки read; его 24 итерации с sleep только на пустом
  read не гарантируют 10-секундное окно. Не использовать как доказательство
  отсутствия события.
- [sap_mlme.c:270–295](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/drivers/net/wireless/scsc/sap_mlme.c#L270):
  сначала slsi_rx_blocking_signals, затем MLME_SCAN_DONE_IND по scan_id>>8,
  IND по vif при nonzero, иначе scan_id>>8 (отдельная GSCAN ветка).
  sap_mlme.c:192–217 enqueue; 173–187 worker; 94–105 dispatch.
  Сигналы имеют разные scan_id: sampler их не хранит.

### E0. Сверить локальный исходник и старый лог

На хосте (POSIX sh; K — фактический local checkout, путь из round 1):

~~~sh
K=/mnt/external/Hermes/m6/fiiokernel
S="$K/drivers/net/wireless/scsc"
test -d "$S" || exit 1
git -C "$K" rev-parse HEAD || :
for f in hip4.c hip4_sampler.h hip4_sampler.c fapi.h sap_mlme.c hip.c rx.c mlme.c cfg80211_ops.c debug.c debug.h procfs.c dev.c; do
  sha256sum "$S/$f"
done
grep -n -A 5 -B 5 'SCSC_HIP4_SAMPLER_SIGNAL_CTRL' "$S/hip4.c" "$S/hip4_sampler.h"
grep -nE 'struct fapi_signal_header|define fapi_get_sigid|^#define (MLME_ADD_SCAN_(REQ|CFM)|MLME_SCAN_(IND|DONE_IND)|FAPI_RESULTCODE_SUCCESS)' "$S/fapi.h"
grep -nE 'ev.record(_num)? =|KFIFO_FULL|hip4_sampler_open|hip4_sampler_read' "$S/hip4_sampler.c"
grep -nE 'slsi_rx_blocking_signals|MLME_SCAN_(IND|DONE_IND)|slsi_rx_enqueue_netdev_mlme|slsi_rx_netdev_mlme_work' "$S/sap_mlme.c"
grep -nE 'Unexpected cfm|exp cfm|rx  cfm|scan_id|cfg80211_inform_bss_frame|No Channel info' "$S/rx.c"
grep -nE 'No cfm|Confirm .*lost|slsi_mlme_wait_for_cfm|mlme_add_scan_cfm|Global sig_wait' "$S/mlme.c"
~~~

Если local call site/defines отличаются — пересчитать таблицу по local
source и приложить diff; не декодировать старые logs по чужой таблице.
Если совпали, для старого hipsam2 текста (фактический файл подставить):

~~~sh
awk '/p1=0x20|p1=0x21/ { print $0; if ($0 ~ /p3=0x20 p4=0x05/) a++;
  if ($0 ~ /p3=0x21 p4=0x05/) c++;
  if ($0 ~ /p3=0x23 p4=0x00/) i++;
  if ($0 ~ /p3=0x23 p4=0x01/) d++ }
  END {print "REQ",a+0,"CFM",c+0,"IND",i+0,"DONE",d+0}' hipsam2.log
~~~

Считать только в направлении из таблицы; при смешанных/повторных runs
разделить по opens/boot и проверить n (верхние два бита — флаги).
В этом awk условие отбора допускает оба направления, поэтому числа
при unexpected direction требуют ручной сверки. Сохранить исходный
лог, не редактировать receipt. Откат: нет изменений устройства.

## 3. Ранжирование гипотез

1. **H3: SCAN_IND дошёл до HIP4, но потерялся после него / GET_SCAN
   наблюдатель неполный.** Приоритет максимальный: по текущему mapping
   уже есть IND. Проверить соответствие scan_id, route to VIF, worker,
   scan cache, frequency и cfg80211 dump. Falsified if: matching IND
   попадает в cfg80211 с валидным channel/frame, BSS виден свежим в
   независимом dump (тогда ошибка наблюдателя), либо raw/logging
   докажет, что предполагаемые IND принадлежат не этому скану.
2. **H2: firmware завершил scan без пригодных для текущего AP результатов.**
   Сохраняется только в уточнённом виде: IND могут быть чужими, invalid
   payload, либо отсутствовать при контролируемом AP. Falsified if:
   matching IND содержит валидные beacon/probe response нашего AP и
   нормальную частоту; тогда fault выше firmware RX. Наличие соседнего
   BSSID не доказывает работу association, но опровергает полный RF mute.
3. **H4: CFM отсутствует или не принят waiter.** Теперь низкий приоритет:
   0x2105 есть в отчёте и ACK=0. Falsified if: matching receiver_pid/vif
   и expected ID, result_code=0, slsi_mlme_add_scan return=0. При
   совпавшем исходнике ACK уже сильный proxy; не создавать timeout
   специально. Нет CFM и ACK=0 одновременно — сначала проверить
   correlation, sampler loss/ABI, а не объявлять firmware defect.
4. **H5: association независимо от scan-cache.** Это альтернативный путь
   проверки, а не причина пустого dump. Falsified if: явный BSSID+freq
   не доходит до CONNECT при точной проверке driver/core preconditions,
   либо matching CONNECT_IND сообщает failure (не доказывает невозможность
   scan fix). Успешная open association отделяет этот путь от BSS cache.

## 4. Где отличить CFM, routing, worker и cfg80211 без rebuild

### CFM: scan_id не ключ waiter

[mlme.c:205–295,341–345](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/drivers/net/wireless/scsc/mlme.c#L205):
slsi_mlme_tx_rx выбирает global sig_wait для dev=NULL, задаёт req_id,
cfm_id и process_id, пишет sender_pid, отправляет, ждёт completion.
[rx.c:1971–2023](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/drivers/net/wireless/scsc/rx.c#L1971):
RX CFM выбирает VIF-specific waiter если netdev существует, иначе global;
сравнение id + receiver_pid, не scan_id. При совпадении кладёт skb,
complete(); при несовпадении Unexpected cfm(0x..., pid:..., vif:...).
ADD_SCAN_REQ global vif=0 (mlme.c:1382), scan_id=(ifnum<<8)|SLSI_SCAN_HW_ID.
[fapi.h:1329–1337](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/drivers/net/wireless/scsc/fapi.h#L1329)
CFM содержит vif, result_code и scan_id; последний не проверяется
в ordinary add_scan success ветке. Ошибка scan_id относится прежде
всего к IND/DONE routing, не к matching CFM.

[mlme.c:94–133](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/drivers/net/wireless/scsc/mlme.c#L94):
No cfm(0x2105) for req(0x2005) senderid=..., Timeout - confirm ... not
received from chip, Confirm ... lost, WARN mismatched ID/PID. Это timeout
waiter, не самостоятельное доказательство отсутствия CFM в transport.
missing_cfm_ind_panic default true (45–47); не менять и не индуцировать
пропуск CFM, при новых fault/recovery остановиться. mlme.c:1451–1453
логирует mlme_add_scan_cfm(result:...) ERROR для non-success.
[hip.c:215–247](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/drivers/net/wireless/scsc/hip.c#L215)
может отказать при unregistered SAP или поглотить UDI-range receiver_pid
до SAP; здесь же raw logging UDI/logring до routing.

### IND/DONE: результат мог прийти, но не стать BSS

- sap_mlme.c:270–295 и rx.c:2024–2051: blocking IND waiter может поглотить
  matching IND, затем обычная IND маршрутизация по vif/scan_id. Обычный
  scan nonblocking; не смешивать с connect scan.
- sap_mlme.c:192–217: !dev -> -ENODEV, is_fw_test -> drop, иначе enqueue;
  173–187 worker вызывает dispatch. RX HIP4 и worker — разные точки.
- [rx.c:300–365](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/drivers/net/wireless/scsc/rx.c#L300):
  DBG3 mlme_scan_ind(interface,scan_id) bssid; GSCAN/P2P special case,
  scan_id&0xff, WARN если >= SLSI_SCAN_MAX; vif!=0 & original scan_id=0
  сохраняет roaming/connect skb отдельно; иначе slsi_add_to_scan_list
  (142–265) / P2P list. Проверить allocation errors, SSID IE, frame len,
  cache insertion; нельзя на основании entry log считать insertion успешным.
- [rx.c:468–560](https://github.com/FiiOapp/FiiO_Kernel_Android_M6-M7-M9/blob/master/drivers/net/wireless/scsc/rx.c#L468):
  DONE берёт vif_mutex/scan_mutex, masks scan_id, cancel timeout,
  slsi_scan_complete; wrong scan ID или NULL scan_req -> early return;
  DBG3 mlme_scan_done_ind, dequeue + freq/RSSI/BSSID, purge result limit.
  cfg80211_scan_done(false) на 522. Один и тот же scan_mutex исключает
  простую гонку DONE до установки scan_req в matching ordinary path.
- rx.c:106–140: slsi_find_scan_channel, FW freq/2, mgmt frame length,
  cfg80211_inform_bss_frame; DBG1 No Channel info found for freq.
  BSS return не логируется сам по себе, put_bss не означает отсутствие
  cache entry. dev.c:69–71,93–95 max_scan_result_count (default 200);
  только читать. При IND и no BSS это гораздо полезнее новых MIB.
- fapi.h:1682–1703 содержит scan_id, vif, channel_frequency, rssi
  и variable payload. Для полного кадра — только matching UDI/logring
  decoder, не пытаться извлечь их из sampler ID.

### Где читать

- /proc/driver/hip4/history и info — при наличии (hip4.c:113–203,
  1183–1192; 32 history groups, consecutive identical ID/direction
  сжаты в cnt, timestamp last_time). History — независимый ID check,
  не full payload; кольцо ограничено. /proc/driver/unifi*/status, build,
  vifs, sta_bss (procfs.c:906–941) — состояние/VIF, не счётчики CFM.
  sta_bss — текущий STA BSS, не полный scan cache. /proc/interrupts
  лишь transport liveness. Не читать reset-on-read tcp_ack_suppression
  и не писать procfs test/config nodes.
- debug.c:61–89,248–303; debug.h:113–149,200–223:
  уровни driver 0–4, DBG3 нужен для rx/exp cfm и IND, DBG4 для freq.
  Значение 5 может быть принято, но новых уровней не создаёт.
  dmesg -n 5 меняет console_loglevel, не driver filter и не содержимое
  ring; не применять. CONFIG_SCSC_WLAN_DEBUG либо compatibility/logring
  redirects (debug.h:240+) меняют доступность логов. Одного факта
  существования writable slsi_dbg_lvl_* недостаточно. Живой sampler
  и отсутствие DBG не доказывают конкретный Kconfig. Не менять all:
  override перезаписывает каждый filter, восстановить только all нельзя.
- Если нет DBG: round 1 E2b, только отдельный instance ftrace при
  доступности symbols, или matching UDI read-only collector.
  Не писать addresses, не строить kernel/module. /proc/config.gz
  (если есть), kallsyms и наличие узлов дают capability, не proof of call.

## 5. E1 — один контролируемый scan, независимый dump и HIP4

Preflight из round 1 §4: same RAM boot, PID1 BusyBox, USB pinned SSH,
stock partitions ro,noload/norecovery, /run RAM, wlan0 UP managed
disconnected, нет DHCP/WPA/BT concurrent scan, route не через wlan0.
Не удалять чужие sockets/processes. Перед запуском зафиксировать
реальный AP на 2.4 GHz 1/6/11, видимый, 20 MHz, второй клиент
подтверждает BSSID/channel/beacon. PSK для скана не нужен.
Не считать hellyeah контрольным AP, пока не подтверждены band/channel,
BSSID и разрешение владельца. На устройствах с поддержкой iw и timeout
(BusyBox syntax проверить): команда ниже выбирает **один** active wildcard
на известной частоте; не запускать одновременно wscan_full.
Если iw не stage-нут, взять проверенный ARM32 build либо исправить
userspace observer по round 1 §2.2; старый getscan.c не годится для
строгого negative. Readiness listener проверить по strace при наличии:
NETLINK_ADD_MEMBERSHIP, не просто PID; без этого negative multicast
невалиден. iw scan (-u при поддержке) сам ждёт completion и делает dump;
проверить iw help, предпочтителен независимый event observer.

Сначала read-only инвентаризация:

~~~sh
find /sys/module -name 'hip4_sampler_enable'
find /sys/module -name 'slsi_dbg_lvl_mlme'
find /sys/module -name 'max_scan_result_count'
cat /sys/devices/virtual/hip4_sampler/hip4_0_sam_str/dev
ls -l /dev/hip4_0_sam_str /proc/driver/hip4 /proc/driver/unifi* 2>/dev/null
command -v iw; command -v timeout
iw dev wlan0 info
iw dev wlan0 link
~~~

Следующий блок — целиком одним shell. Указать **фактический** FREQ и
parameter directory из inventory. Не mknod поверх существующего файла;
если node отсутствует, разрешён RAM-only node по текущему sysfs dev.
Скрипт не меняет sample_* (требует уже Y). Включает только MLME level 4
при наличии, восстанавливает original value; если debug node отсутствует,
собирает sampler/history без debug. Предел записи raw 4 MiB? Нет:
streaming FIFO 4 MiB по умолчанию, файл может быть больше; ниже ulimit
-f 8192 ограничивает файл (проверить единицы shell, обычно 512-byte
blocks в ash; это также cap для остальных файлов данного subshell).
При достижении cap/EIO/reader exit отрицательный результат невалиден.
Не включать фоновый tracing или all debug одновременно.

~~~sh
# example FREQ, replace with verified controlled AP channel
FREQ=2437
P=/sys/module/scsc_wlan/parameters
N=/dev/hip4_0_sam_str
(
  umask 077
  set -e
  D="/run/m6-wifi-r2-$(cat /proc/sys/kernel/random/boot_id)-$$"
  mkdir "$D"
  echo "$D"
  ulimit -f 8192
  RP= EP= MADE=0 OLD=
  L="$P/slsi_dbg_lvl_mlme"
  cleanup() {
    if [ -n "$EP" ]; then kill "$EP" 2>/dev/null || :; wait "$EP" 2>/dev/null || :; fi
    if [ -n "$RP" ]; then kill "$RP" 2>/dev/null || :; wait "$RP" 2>/dev/null || :; fi
    if [ -n "$OLD" ]; then printf '%s\n' "$OLD" > "$L" || echo RESTORE_FAILED >&2; fi
    if [ "$MADE" = 1 ]; then rm -f "$N"; fi
  }
  trap cleanup 0
  trap 'exit 130' INT
  trap 'exit 143' TERM HUP
  test "$(cat "$P/hip4_sampler_enable")" = Y
  test "$(cat "$P/hip4_sampler_sample_fapi")" = Y
  if [ ! -e "$N" ]; then
    IFS=: read -r MA MI < /sys/devices/virtual/hip4_sampler/hip4_0_sam_str/dev
    case "$MA:$MI" in *[!0-9:]*|:*) exit 2;; esac
    test -n "$MI"
    mknod -m 600 "$N" c "$MA" "$MI"
    MADE=1
  fi
  test -c "$N"
  # manually verified existing node major/minor above; no competing reader
  cat /proc/sys/kernel/random/boot_id > "$D/boot0"
  cat /proc/uptime > "$D/time0"
  dmesg > "$D/dmesg0"
  cat /proc/interrupts > "$D/irq0"
  snap() {
    for f in /proc/driver/hip4/info /proc/driver/hip4/history /proc/driver/unifi*/status /proc/driver/unifi*/vifs; do
      [ -r "$f" ] || continue
      echo "=== $f"; timeout 3 cat "$f" || echo READ_FAILED
    done
    for f in "$P"/max_scan_result_count; do [ ! -r "$f" ] || cat "$f"; done
  }
  snap > "$D/proc0"
  if [ -r "$L" ] && [ -w "$L" ]; then
    OLD=$(cat "$L"); printf '%s\n' "$OLD" > "$D/mlme.old"
    printf '4\n' > "$L"
    cat "$L" > "$D/mlme.active"
  fi
  # One blocking open held across scan; unlike short nonblocking reads.
  cat "$N" > "$D/hip.bin" 2>"$D/hip.err" &
  RP=$!
  j=0
  while [ "$j" -lt 5 ]; do
    kill -0 "$RP" || exit 3
    ls -l "/proc/$RP/fd" 2>/dev/null | grep -F "$N" && break
    j=$((j+1)); sleep 1
  done
  test "$j" -lt 5
  timeout 45 iw event -t > "$D/events" 2>&1 &
  EP=$!
  sleep 1
  kill -0 "$EP"; kill -0 "$RP"
  cat /proc/uptime > "$D/trigger.time"
  rc=0
  timeout 20 iw dev wlan0 scan freq "$FREQ" > "$D/scan" 2>&1 || rc=$?
  printf '%s\n' "$rc" > "$D/scan.rc"
  # Immediately after iw completes; separate independent cache dump.
  cat /proc/uptime > "$D/dump.time"
  rc=0
  timeout 5 iw dev wlan0 scan dump > "$D/dump" 2>&1 || rc=$?
  printf '%s\n' "$rc" > "$D/dump.rc"
  snap > "$D/proc1"
  cat /proc/interrupts > "$D/irq1"
  kill -0 "$RP" || echo READER_EXITED > "$D/invalid"
  kill -0 "$EP" || echo EVENT_EXITED >> "$D/invalid"
  kill "$RP" 2>/dev/null || :
  wait "$RP" 2>/dev/null || :
  RP=
  dmesg > "$D/dmesg1"
  cat /proc/uptime > "$D/time1"
  cat /proc/sys/kernel/random/boot_id > "$D/boot1"
  cmp "$D/boot0" "$D/boot1"
  wc -c "$D/hip.bin"
  sha256sum "$D/hip.bin" > "$D/hip.sha256"
  grep -E 'cfm\(|Unexpected cfm|confirm|mlme_scan|No Channel info|Ctrl: Error|KFIFO|Kfifo_max|FAULT_IND|Nothing to be done' "$D/dmesg1" > "$D/selected" || :
)
~~~

If iw returns error/timeout do not trigger again automatically. The external
timeout only bounds userspace, not kernel request. Compare dmesg0/1 (do
not count historical lines); if ring wrapped, note it. Verify raw reader
exit and Kfifo_max against configured capacity, no EIO, no boot change.
If blocking read doesn't work on actual build, use existing nonblocking
hipsam reader approach but fix deadline/read errors/raw timestamps first
(userspace only); don't silently substitute old hipsam2.c. Capture is
private (SSID/BSSID etc). If an existing listener or sampler owner exists,
stop without touching it. Cleanup trap restores instrumentation; for
pending scan only, after evidence and if no fault/wedge, use one normal
down/up to restore initial disconnected-UP (internal initial_scan may
differ). If healthy completed scan, no down/up needed.

Raw decode host (after SHA256 comparison, source layout verified).
This is a standalone Python3 diagnostic, no external dependencies:

~~~python
import re, struct, sys
from pathlib import Path
from collections import Counter

raw = Path(sys.argv[1]).read_bytes()
hdr = Path(sys.argv[2]).read_text()
names = {int(v,16):n for n,v in re.findall(
    r'^#define\s+(MLME_\w+)\s+(0x[0-9a-fA-F]+)\b', hdr, re.M)}
if not raw or len(raw) % 16:
    raise SystemExit("INVALID: empty/truncated/wrong ABI")
prev = None
counts = Counter()
for num, ts, rec in struct.iter_unpack("<IqI", raw):
    seq = num & 0x3fffffff
    if prev is not None and seq != ((prev+1) & 0x3fffffff):
        print("SEQ GAP", prev, seq)
    prev = seq
    tag, p2, sid = rec >> 24, (rec >> 16) & 255, rec & 65535
    if tag in (0x20, 0x21):
        direction = "TX" if tag == 0x20 else "RX"
        counts[direction,sid] += 1
        print(seq, ts, direction, f"0x{sid:04x}", names.get(sid,"?"),
              f"p2={p2}", f"irqflags={num>>30}")
for (d,s),n in sorted(counts.items()):
    print(d, f"0x{s:04x}", names.get(s,"?"), n)
~~~

Run with raw file and local fapi.h arguments. For tags 0x20/21 p2 must
be zero in matching code. Timestamp monotonic, not wall time. No need to
re-run if E0 raw already covers the boundary and independent dump confirms
it. Acceptance: single TX 0x2005, matched RX 0x2105, count/timestamps
of 0x2300 and 0x2301, exact event and dump rc, actual BSS and age.

| E1 observation | Next action |
|---|---|
| Fresh controlled BSSID in iw dump | Scan works; stop scan debugging; WPA after credentials |
| 2005/2105/2300/2301 and empty independent dump | E2 host routing/cache, not RF reset |
| 2005/2105/2301 and genuinely no 2300 | One controlled active/directed scan or E3 independent connect on own AP |
| 2005, no 2105 + trigger -EIO | Check transport loss, waiter timeout; stop if recovery |
| 2105 seen + Unexpected cfm/No cfm | Host waiter mismatch/late CFM, inspect PID/VIF and raw payload |
| ACK=0 but no 2105 or no 2005 | Check source/reader loss/correlation; no firmware verdict |

## 6. E2 — only when IND is confirmed but cache empty

Choose **one** additional read-only method, not simultaneous all-tracing.
Inspect capability:

~~~sh
T=/sys/kernel/debug/tracing
test ! -r /proc/config.gz || zcat /proc/config.gz | grep -E 'CONFIG_(SCSC_WLAN_DEBUG|SCSC_DEBUG_COMPATIBILITY|SCSC_WLAN_HIP4_PROFILING|SCSC_WLAN_OFFLINE_TRACE|FUNCTION_TRACER|KPROBE_EVENTS)='
test ! -r "$T/available_filter_functions" || grep -E '^(slsi_rx_blocking_signals|sap_mlme_rx_handler|slsi_rx_enqueue_netdev_mlme|slsi_rx_netdev_mlme_work|slsi_rx_scan_ind|slsi_add_to_scan_list|slsi_rx_scan_done_ind|slsi_scan_complete|slsi_rx_scan_pass_to_cfg80211|cfg80211_inform_bss_frame)([[:space:]]|$)' "$T/available_filter_functions"
test ! -r "$T/available_events" || grep -E 'cfg80211:.*(scan|bss)' "$T/available_events"
ls -l /dev/s5n2560udi* /dev/scsc*log* 2>/dev/null || :
~~~

If MLME debug E1 already shows IND interface/scan_id and DONE + drain
freq, use that instead. If not, and separate instance supports function
tracer/filter, do one scan with exact supported names. Create only our
instance, no global tracing:

~~~sh
T=/sys/kernel/debug/tracing
I="$T/instances/m6wifi_r2"
(
  set -e
  umask 077
  D="/run/m6wifi-r2-trace-$$"; mkdir "$D"; echo "$D"
  test -d "$T/instances"; test ! -e "$I"; mkdir "$I"
  trap 'echo 0 > "$I/tracing_on" 2>/dev/null || :; rmdir "$I"' 0
  trap 'exit 130' INT; trap 'exit 143' TERM HUP
  test -w "$I/set_ftrace_filter"; test -w "$I/current_tracer"
  grep -qw function "$I/available_tracers"
  echo 0 > "$I/tracing_on"
  grep -E '^(slsi_rx_blocking_signals|sap_mlme_rx_handler|slsi_rx_enqueue_netdev_mlme|slsi_rx_netdev_mlme_work|slsi_rx_scan_ind|slsi_add_to_scan_list|slsi_rx_scan_done_ind|slsi_scan_complete|slsi_rx_scan_pass_to_cfg80211|cfg80211_inform_bss_frame)([[:space:]]|$)' "$T/available_filter_functions" | awk '{print $1}' > "$D/filter"
  test -s "$D/filter"
  cat "$D/filter" > "$I/set_ftrace_filter"
  echo function > "$I/current_tracer"
  echo 1 > "$I/tracing_on"
  rc=0
  timeout 20 iw dev wlan0 scan freq "$FREQ" > "$D/scan" 2>&1 || rc=$?
  echo "$rc" > "$D/scan.rc"
  echo 0 > "$I/tracing_on"
  cat "$I/trace" > "$D/trace"
  timeout 5 iw dev wlan0 scan dump > "$D/dump" 2>&1 || :
  dmesg > "$D/dmesg"
)
~~~

Verify trace actually enabled; missing symbol/inlining/filter rejection
is a limitation, not negative execution evidence. Function entry doesn't
prove return. If need exact return, use optional bounded kretprobe
from round 1 E2b with owner-exclusive registration/cleanup; not necessary
for every case. Compare IND dispatch, add_to_scan_list, drain,
inform_bss_frame and independent dump. If trace instance unsupported,
do not take over global tracer. Instead review actual UDI support:
udi.c and matching header UNIFI_SET_UDI_ENABLE (round 1 E2b), or
existing binary logring reader, not guessed ioctls. UDI/logring
must preserve raw FAPI header + field offsets, direction, lengths.
Collect only own scan, no TX injection/UDI test commands/firmware writes.
At host decode receiver_pid vs request sender_pid, vif, scan_id,
result_code, frequency and mgmt subtype/BSSID. Exact source
fapi.h:1329–1337,1682–1703; use offsetof(struct fapi_signal,...)
from matching header, not magic offsets into UDI wrapper. No access
to full frame = payload fields remain unknown; don't claim RF defect.

Decision: IND arrived but no worker -> inspect VIF routing and worker;
worker but no enqueue/drain -> inspect scan_id/list and limits;
drain but no cfg80211 call -> channel/management frame; call but no BSS
-> check return or independent dump timing/identity. If evidence points
to local driver defect requiring kernel changes, document exact boundary
and stop patch attempts under no-rebuild constraint. Do not fake BSS.
Rollback: instance removed; if pending scan, standard down/up as E1.

## 7. E3 — direct CONNECT: optional, after E1 (or E2 unavailable)

Public cfg80211_ops.c:717–983: .connect exists, .auth/.assoc absent
(table 2690–2720). Without explicit BSSID and no BSS, slsi_connect
does internal slsi_mlme_connect_scan before ADD_VIF (857–900).
With explicit BSSID it tolerates missing sta_bss (901–905); supply
**real frequency as well**: mlme.c:2328 dereferences channel->center_freq.
Do not test NULL channel. Core may still reject request; and firmware
may scan internally. CONNECT is not guaranteed RF-scan bypass.
CONNECT cancels outstanding scan and calls slsi_scan_complete(false)
(846–853), creates VIF (911), activates (915), carrier on early (952),
then calls slsi_mlme_connect (954). Therefore mixing CONNECT into scan
test destroys evidence. CFM success is request acceptance, not
association. Carrier alone is particularly misleading here.

No PSK for hellyeah: **do not send malformed/open CONNECT to that WPA
network, guess password or alter owner AP security.** Scan and source
tests are PSK-free. For independent association test only use own
isolated visible open hotspot with known BSSID/freq, no forwarding,
no DHCP client on M6; second client confirms it works. If unavailable,
skip E3 and wait for owner-authorized PSK/BSSID/freq. For WPA2 use
vendor supplicant E5/E6 from round 1: ap_scan=1 typically needs scan
results; ap_scan=2 not guaranteed for nl80211, no blind change.
Raw iw connect only suitable for open/WEP diagnostic, not WPA2 four-way;
do not treat NL80211_CMD_CONNECT with PSK as an autonomous supplicant.
A custom WPA raw probe would need correct RSN/AKM/cipher IEs and
EAPOL/key management; unnecessary now. Never log/store PSK in repo,
argv, raw captures or shell history; private RAM profile UID1010.

For actual own open AP, after E1 fully completed, use same verified
sampler capture pattern but replace the scan/dump lines with following
block in its own run; add disconnect in outer cleanup **before** stopping
sampler so teardown visible. No extra scan. If no capture available,
the following standalone POSIX-sh block is sufficient to test link
with events. Set variables in same shell to measured values (no defaults).

~~~sh
: "${SSID:?set own isolated open AP SSID}"
: "${FREQ:?set measured 2.4GHz frequency}"
: "${BSSID:?set measured own AP BSSID}"
(
  umask 077
  D="/run/m6wifi-r2-connect-$$"; mkdir "$D"; echo "$D"
  EP=
  cleanup() {
    timeout 5 iw dev wlan0 disconnect > "$D/disconnect" 2>&1 || :
    [ -z "$EP" ] || { kill "$EP" 2>/dev/null || :; wait "$EP" 2>/dev/null || :; }
    timeout 3 iw dev wlan0 link > "$D/link.after" 2>&1 || :
  }
  trap cleanup 0
  trap 'exit 130' INT; trap 'exit 143' TERM HUP
  dmesg > "$D/dmesg0"
  timeout 30 iw event -t > "$D/events" 2>&1 &
  EP=$!; sleep 1; kill -0 "$EP" || exit 2
  rc=0
  timeout 15 iw dev wlan0 connect "$SSID" "$FREQ" "$BSSID" > "$D/connect" 2>&1 || rc=$?
  echo "$rc" > "$D/connect.rc"
  sleep 5
  timeout 3 iw dev wlan0 link > "$D/link" 2>&1 || :
  dmesg > "$D/dmesg1"
)
~~~

Expected FAPI: ADD_VIF_REQ 0x2007 / CFM 0x2107, then CONNECT_REQ
0x200b / CFM 0x210b / CONNECT_IND 0x2303 (fapi.h:608,612,648,652,693).
Source mlme.c:2343–2353 checks CFM result. CONNECT_IND status and iw
link to exact controlled BSSID establish association; AP-side log
positive control desirable. No association => locate first missing
step; don't conclude hardware failure from -ENOENT/-EINVAL before
ADD_VIF. No DHCP/route change in this experiment. Rollback one command
timeout 5 iw dev wlan0 disconnect; verify Not connected, no IP/routes
added. If stuck but system healthy, one standard wlan0 down/up;
if fault/panic/D-state or USB loss, STOP, verified RAM boot path
from Android, never flash. Do not add AP to persistent config.

## 8. Cost / next checkpoint / stop conditions

E0 is essentially free, E1 one standard scan on known channel, E2
one targeted observation only if E1 confirms host-side loss. E3 adds
VIF allocation, firmware authentication/association, risk of PHY fault,
teardown, AP control and possibly additional internal scan. It is
not cheaper than reading existing IDs. With no authorized PSK,
full WPA2 direct test is currently blocked; no blocker to E0/E1.
Do not return to HCF, CRDA, manual activation, calibration, or raw
SCSC register writes without new direct evidence.

Receipt for next round: local tree commit/hashes/grep file:line; boot UUID;
raw/text SHA and corrected counts (REQ/CFM/IND/DONE); sampler error/max,
timing; exact iw exit, event and BSS/age/frequency; MLME debug presence,
CFM PID/scan_id/result only if actually read; earliest missing host stage;
actual rollback and unchanged stock mount state. Sanitize BSSID/SSID and
credentials before public commits. If open CONNECT tested, receipt includes
ADD_VIF/CONNECT IDs and event/link/cleanup. A positive open association
is diagnostic only. Wi-Fi PASS still requires WPA2 four-way + DHCP +
gateway twice on separate fresh RAM boots. No runtime test or kernel
build executed by consultant.
