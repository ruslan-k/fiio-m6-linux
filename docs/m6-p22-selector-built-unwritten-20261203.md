# p22 selector image built, not written (2026-12-03)

## What exists now

`~/m6-build/boot-output/p22-selector/p22-selector.partition.img`

- 27,262,976 bytes, same length as the live partition
- sha256 `b2f8ee78…6e7397`
- base: live p22 `ff2dc01b…eb762` (our CompasOS recovery)
- header untouched: load = entry = `0x40800000`, `ih_size` 4,884,627, valid CRC
- 403 archive entries (399 unique names, a few hard-link duplicates counted twice);
  two of them changed; the note below explains the count

Change is exactly two entries:

| entry | before | after |
| --- | --- | --- |
| `init` | 382,384-byte CompasOS ELF | 5-line `/bin/sh` selector |
| `init.compasos` | — | the same 382,384 bytes, untouched |

The selector logs to `/m6-selector.log` and then `exec`s `/init.compasos` with
the original arguments, so a wrong selector costs the log line, not the boot.

The build round-trips the image it is about to ship and asserts that every other
entry is byte-identical to the original. That assertion is what the previous two
attempts lacked: they walked the archive with an arithmetic that only matched
the first few entries, then wrote a corrupt archive.

Note on the count: the parser reports 403 entries because the original archive
carries a few hard-link duplicates that appear twice. `changed_entries` is the
honest list — two.

## Still blocked, and why

The vendor fastboot does not answer `getvar partition-size:recovery` (empty
value, protocol 0.4). So we have **no evidence that `flash recovery` exists or
works on this loader**, and the consultation's rule stands: no write to p22
without a demonstrated independent restore path.

Writing p22 from rooted Android with `dd` is possible and was done before, but
calling it independent is wrong — the same USB/adb path that would carry the
write would carry the rollback, and the rollback source is the partition we
just overwrote. That is why the image stays on disk, unwritten.

## Decision needed

Either (a) accept a p22 write with Android-`dd` as the restore mechanism and
test the selector with the unit in hand, or (b) get a second recovery path
first (fastboot `flash` proven, or an SD-card boot / UART we do not have yet).
Nothing on the device has been modified.
