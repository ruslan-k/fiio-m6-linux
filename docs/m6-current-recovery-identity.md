# M6 state correction (read-only, 2026-12-03)

**Do not base a flash decision on earlier reports that call the current p22
CompásOS.** The live `recovery` symlink resolves to `/dev/block/mmcblk0p22`.
Its MD5 is `4112b75b03619e0d3be2f9d4f4676078` and the matching full
27,262,976-byte backup has SHA-256
`ff2dc01bd297ae160a7a35471c5c32c4aaf7485dd0ec5269a3b4c794bf8eb762`.
The uImage at offset 0 inflates to a cpio with 399 distinct names, including:

- `init` (382,384-byte ELF, SHA-256 `d8bb0f92…`)
- `sbin/recovery` (892,960-byte ELF, SHA-256 `5fe9572a…`)
- `sbin/magisk` (161,624-byte ELF)
- `.backup/init` (810,720-byte stock Android init)

No entry names CompásOS. These bytes are the **third-party root-patched Android
recovery**, not our Linux. The user's physical screen showed the Android recovery
menu; `/cache/recovery/last_log` records `/sbin/recovery` and a 2019-12-13 build.
The earlier assertion of a separate built-in recovery or a different
kernel/ramdisk dispatch was unsupported. `adb reboot recovery` in this run did
*not* produce an observable Linux USB gadget. A past probe did boot Linux from
p22, but it had installed a **different image**; do not conflate that historical
result with this live partition.

`kernel` is byte-identical to the OTA kernel through its 13,285,184-byte
payload and zero-padded to 20,971,520 bytes. `ramdisk` is byte-identical to
p28 (5,242,880 bytes; Android/Magisk). p3/misc remained unchanged after the
recovery test. No partition was written in this investigation.

The offline `p22-selector.partition.img` based on this recovery is **not** a
Linux selector and must not be flashed. GabagoolOS is the desired future
player; hardware boot and app port are separate acceptance gates.
