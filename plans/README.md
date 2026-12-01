# Consultant plans

Each round the consultant writes ONE new file: `plans/YYYY-MM-DD-<topic>.md`
(topic: `audio`, `wifi`, `both`). Never edit an older plan. The owner applies the
steps and records outcomes in `../LOG.md`.

Rules the owner cannot relax:

- no kernel rebuild;
- never flash `kernel` / `ramdisk` / `dtb`; stock partitions stay `ro,noload`;
- every experiment reversible with one command;
- never copy RF calibration, platform IDs or per-device data from another unit;
- audio PASS = ordered three-tone pilot audible at the 3.5 mm jack, twice, on
  fresh RAM boots; Wi-Fi PASS = association + WPA2 four-way + DHCP + gateway,
  twice, on fresh RAM boots.

Plans delivered so far (kept for history):

- `../BRINGUP-PLAN.md`
- `../AUDIO-WIFI-FIX-PLAN.md` — round 1, both topics, P0/P1 gates
