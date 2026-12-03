# p22 restore baseline and rescue re-check (2026-12-03)

Consultation: `chatgpt-use` request `m6-r9`. It answered three things that
change the next step, and it set a hard stop.

## The pinned "stock" recovery is not factory

The live p22 readback (`ff2dc01b…`, 27,262,976 B) carries a valid legacy uImage
header and inflates to a 7,827,912-byte cpio with 403 entries: it is our
CompasOS image, not a vendor recovery. The pinned
`~/fiio-m6-stock-backup-20260827/recovery.bin` (`dc159259…`, 27,279,579 B) does
**not** inflate at all and differs from the live partition from byte 559
onwards, with the header declaring a 4,729,470-byte gzip member in both. It is
therefore an unverified artefact and its name was misleading. The only factory
bytes we hold are the OTA's `recovery` payload.

## Restore baseline (decided)

| artefact | sha256 | role |
| --- | --- | --- |
| `~/.hermes/cache/m6-i0/restore-p22/p22-live-20261203.bin` | `ff2dc01b…eb762` | operational restore baseline (current proven Linux recovery) |
| `~/.hermes/cache/m6-i0/restore-p22/p3-baseline.bin` | `bb9f8df6…3af8` | misc/BCB baseline |
| OTA 1.0.4 `recovery` | `8e34b515…d9d7` | factory restoration candidate, needs script validation |
| old pinned backup | `dc159259…5feb0` | relabelled **unverified**, not a restore source |

## Rescue re-checked on hardware today

Today's earlier runs left the unit in fastboot with a persistent-USB state where
`getvar` returned an empty answer. `fastboot reboot` was accepted (`OKAY`), the
device returned to Android, and `boot_completed=1` with p28 `6383e695…` and p22
`4112b75b…` unchanged. So there are two working exits from fastboot on this
unit: `fastboot boot <control image>` and plain `fastboot reboot`.

What is **not** demonstrated: writing p22 from fastboot. The vendor fastboot
answered `getvar all` with an empty line and 0.4 protocol, so we do not know
whether `flash recovery` exists or works. The only p22 write ever performed was
from rooted Android via `dd`.

## Hard stop from the consultation

> If independent fastboot restoration cannot be demonstrated, do not install the
> selector.

Before any p22 selector write, the following must hold:

1. A verified byte-identical backup of the current p22 exists off-device (done)
   **and** can be written back from a state that does not depend on the image
   under test. Today that state is rooted Android plus `dd`, which is not
   independent of p22 — the recovery image does not affect Android boot, but the
   argument is weak and must be stated as such.
2. A cold Android boot after any write, with p27/p28/p29/p32 hashes unchanged.
3. The selector change stays inside the proven p22 userspace: same header, same
   addresses, same compression, CRCs recomputed.

## Not done

No write of any partition. No selector installed.
