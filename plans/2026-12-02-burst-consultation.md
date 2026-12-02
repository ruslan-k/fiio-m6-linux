# Burst-localization consultation

Request `m6-burst-localization-02`, model high. Advisory, not observed results.

## Smallest discriminating observation

During the planned associated wakelock A/B/A, sample **HIP4 Q1W/Q1R indices every 200 ms**, if exposed, alongside the existing packet captures. Keep sampling identical across phases and log locally, not over SSH.

Match frames using source, destination, ICMP type, ID and sequence. For each direction independently, calculate:

\[
D_i=(t_{rx,i}-t_{rx,ref})-(t_{tx,i}-t_{tx,ref})
\]

This cancels constant clock offsets and reveals relative queueing delay, assuming negligible drift.

| Observation | Interpretation |
|---|---|
| Q1W advances, Q1R stalls, then catches up | HIP4 consumption/backpressure implicated |
| Q1R advances normally, wired delivery bursts | Blockage downstream of HIP4 consumption |
| Bursts disappear only under wakelock | Host power-management involvement favored |
| No reproducible A/B difference | Host suspend hypothesis weakened |

The repository's [previous datapath report](https://github.com/ruslan-k/fiio-m6-linux/blob/875dc03/docs/wifi-native-wpa-data-path-20261202.md) already demonstrated Q1R +10 without corresponding AP Ethernet delivery. Q1R advancement therefore cannot establish successful RF transmission or ACK reception.

**Limitations:** I verified the repository reports, not the new raw pcaps. AP buffering and MAC retry stalls remain possible. Polling itself may affect sleep.

Preserve this associated boot. Do not change supplicant, WLAN power-save, firmware or router settings.
