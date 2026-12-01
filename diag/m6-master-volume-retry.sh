#!/bin/sh
# Master volume parity with Android (-60.5 dB). Codec may probe after early boot,
# so retry until /dev/snd/controlC0 answers. One value -> both channels; "134,134" -> ENXIO.
i=0
while [ "$i" -lt 20 ]; do
    if amixer -c 0 cset numid=48 134 >/dev/null 2>&1; then exit 0; fi
    sleep 0.5; i=$((i+1))
done
exit 1
