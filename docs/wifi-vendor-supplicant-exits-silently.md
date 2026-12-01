# Vendor supplicant: бинарник 32-битный ARM, запускается, но выходит с rc=255 без вывода

Boot `bbc1f1ad`. Работа с `/opt/m6-wpa/wpa_supplicant` (v2.6-devel-7.0, Android bionic).

## Что проверено

| проверка | результат |
|---|---|
| `head -c 18 wpa_supplicant` | `ELF 01 01` = **32-bit ARM**, `e_type=3` (ET_EXEC) |
| `-v`, `-h` | работают, печатают версию/usage, `RC=0` — 32-битный запуск в принципе возможен |
| `-iwlan0 -c<conf>` | `RC=255`, **ноль байт вывода** |
| `-d`, `-dd`, `-f<file>`, `-t` | меняют только формат вывода; все сочетания дают либо usage, либо молчаливый rc=255 |
| argv, как их видит бинарник | `/run/argv.sh` подтвердил: `[-Dnl80211] [-iwlan0] [-c/run/wc.conf]` — разбор корректный |
| пробел между флагом и значением | `usage:` — этот build принимает **только слипшуюся** форму `-iwlan0`, `-c<file>` |
| конфиг | `/run/wc.conf` mode 644, поля валидны (`ctrl_interface`, `ap_scan=1`, `network={...}`) |
| `ld.so` / `/system/bin/linker` из копий | `Permission denied` при exec, даже из `/run` и `/dev/shm` с 755 |
| `noexec` | `/system` монтируется `noexec` — вот источник EACCES на `/system/bin/linker` |

## Где сейчас

`wpa_supplicant` реально стартует (это доказано `-h`/`-v`), но на реальных аргументах умирает
молча с `rc=255` и **не пишет ни в stderr, ни в `-f`-файл**. Логи bionic уходят в `logd`, а
`/dev/socket/logd` в RAM-сборке отсутствует — поэтому объяснения нет.

## Гипотеза (не проверена)

`rc=255` до первой строки `-d`-лога означает падение внутри `wpa_driver_nl80211_init()`:
бинарник — Android-сборка, которая ищет сокеты `logd`/`wpa_supplicant` и, не найдя, выходит.
Он же не открывает `ctrl_interface` из конфига (сокет `wlan0` в `/run/m6-wpa/state` — от
прошлой сессии, не создан этим запуском).

## Следующий шаг

1. Создать заглушку `/dev/socket/logd` (unix dgram) — bionic перестанет молчать и даст
   настоящую причину выхода.
2. Если причина в driver init — перейти на `-D wext` не выйдет (WEXT не реализован, см.
   `wifi-wext-unsupported.md`), значит нужен свой supplicant поверх nl80211.

## Что это не меняет

Сырой `NL80211_CMD_CONNECT` работает до прошивки (`CONNECT_REQ 0x200b` / `CONNECT_CFM 0x210b`,
`docs/wifi-connect-req-cfm-pass.md`), отказ — `0x800C HOST_REQUEST_FAILED`.
