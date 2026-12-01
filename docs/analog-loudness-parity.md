# 3.5 mm loudness: raise Master to Android parity

Date: 2026-12-01, RAM image hw9 (`d5acdff5-...`).

## The problem

`numid=48 "Master Playback Volume"` is `dBscale-min=-127.50dB, step=0.50dB`, two
values. Stock Android runs it at 134 (around -60.5 dB); the RAM image booted at
80 (-87.5 dB), i.e. **27 dB quieter**.

## What works

```
amixer -c 0 cset numid=48 134        # one value -> applied to both channels
amixer -c 0 cget numid=48            # => values=134,134
```

`amixer cset numid=48 134,134` and the two-argument `134 134` both return
`ENXIO / No such device or address` from the codec even though the values land
partially. The single-value form is the reliable write.

## Persistent

`boards/fiio_m6/boot/m6-early-boot.sh` now runs

```
amixer -c 0 cset numid=48 134 >/dev/null 2>&1 || true
```

right after the USB gadget setup, so every RAM boot comes up at Android
loudness without manual steps.

## Verified

Pilot (3 tones, 440/880/1320 Hz, 6 s, stereo 44.1 kHz) played with
`aplay -D hw:0,0` → `RC=0` at `134,134`; the same file was previously inaudible
at `80,80` in the headphones on the desk.
