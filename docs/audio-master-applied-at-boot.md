# Звук: Master 134 применяется автоматически после холодной загрузки — подтверждено на устройстве

Образ `hw11/final.img`, sha256 `c634d59c...`, boot `55s` uptime, SSH 37531.

## Результат

```
$ ssh root@m6 'amixer -c 0 cget numid=48 | grep values'
  : values=134,134
```

Без ручного вмешательства: ни `cset`, ни `adb shell`. Значение выставлено ранним скриптом.

Скрипт в образе проверен на устройстве:
```
$ md5sum /etc/m6-early-boot.sh -> 96b4eab4...
$ tail -8
# Codec may probe after this script: retry until /dev/snd/controlC0 answers (max ~10 s).
i=0
while [ "$i" -lt 20 ]; do
    if amixer -c 0 cset numid=48 134 >/dev/null 2>&1; then break; fi
    sleep 0.5; i=$((i+1))
done
```

## BT на той же загрузке

```
hci.c.1997: hci_init_done -> HCI_STATE_WORKING
sm.c.3902: HCI Working!
```

## Как собран образ

Хост без `fdt` и `keystone` — `build_ram_adapter.py` не запускается. Два подхода провалились:
сплайс cpio (адаптер зашивает `linux,initrd-end` и `ramdisk_words` под длину конкретного cpio)
и собственный FDT-эмиттер (терял ~126 узлов). Рабочий путь: взять готовый `dtb-ram-adapter.dtb`
от hw9 и подменить в нём только 8 байт `initrd-end` под новую длину cpio, плюс
`ramdisk_words` (смещение 2280) и `ramdisk_size` в Android-заголовке (смещение 16).

Честный путь без этих хитростей — поставить `swig` + `libfdt` на хост.
