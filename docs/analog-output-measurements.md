# Analog output verification measurements (M6, RAM Linux)

Imported from the working tree before the repo restructure. Every number below
came from the live unit, not from a model or a plan.

## Measurement chain

- Host mic: Brio 101 mono (`pw-record --target 70`), ALSA node at 48 kHz S16.
- Host output for controls: ALC269VB analog (`speaker-test -D plughw:1,0`)
  and HDMI sink `alsa_output.pci-0000_63_00.1.hdmi-stereo`.
- M6 output: `aplay -D hw:0,0 <verified wav>` from the RAM session.
- Analysis: Goertzel at the played tone frequency in 0.5 s windows, silent
  windows for the same measurement as the noise floor.

## Mic self-test (mandatory before any negative result)

| Test | Mic gain | Tone p90 | Silence p90 | Ratio |
| --- | --- | --- | --- | --- |
| Host analog speaker, 1 kHz | 1.00 | — | — | ~1.0 (inaudible) |
| Host analog speaker, 1 kHz | 1.50 | 61975 | 18095 | **3.4** |
| M6 playing nothing | 1.50 | — | 44145 | — |

The mic was recording at master 1.00 of 1.50 — effectively muted. With the
gain raised the same room tone registered at 3.4x the silence floor, which is
the calibration this measurement chain needs.

## M6 trials

| Trial | Route/level | Tone p90 | Silence p90 | Ratio | Verdict |
| --- | --- | --- | --- | --- | --- |
| 1 kHz, default mixer | DMIX_OUT, 80 | 24851 | 44145 | 0.56 | no tone |
| 1500 Hz, 6 s, default mixer | DMIX_OUT, 80 | max window 16378 | broadband | — | no periodic tone |
| 1 kHz, near field, default mixer | DMIX_OUT, 80 | peaks 39740-67493 | floor ~500-15000 | **up to 5x** | **audible tone** |

Near field = headphone cup against the camera housing (user placed it). Before
that the headphones were on the desk at room distance and produced nothing
above noise, which is why trials 1-2 read negative.

## Mixer observations

- Stock Android idle mixer differs from this RAM boot in only six of 62
  controls: `Master Playback Volume` (134 vs 80), `AudioMixer CH1 XFS`
  (32fs vs 64fs), `AudioMixer CH1 DOUT Select` (AIF4IN vs DMIX_OUT),
  `AudioMixer CH1 Mixer En` (On vs Off), `bypass IIR` and `Bypass FIR` (On vs off).
- Writing `Master Playback Volume` as `134,134` during playback read back and
  stored `134,80`: only channel 0 is written while the stream is running, and
  the value is stale/not re-applied afterwards. Do not trust a multi-channel
  `cset` on this codec; change one channel per write and re-read.
- `DAC_AMP_POWER__` (numid 60) stays `On`; `DAC_AMP_POWER_TEST` (numid 61) is
  `Off`. The physical pump is therefore already enabled in this kernel.
- `AudioMixer CH1 Mixer En` (numid 41) and `CH1 DOUT Select` (numid 38) were
  never exercised in a measured run; they remain untested levers.

## Rules learned

1. Calibrate the mic against a known-good source in the same session before
   accepting any "silence" result.
2. Report the silence floor next to every peak; a lone peak proves nothing.
3. One variable per run, with a verified read-back of the mixer value during
   playback, and restore afterwards.
4. Near-field placement is required for a headphone jack test with a room mic.
