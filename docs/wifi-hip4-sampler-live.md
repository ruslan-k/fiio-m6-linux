# hip4 sampler is live: 1465 records around one scan

Boot `14e37346`. Reader: open `/dev/hip4_0_sam_str` (major 244, minor 0) **and keep it open** —
`hip4_sampler_open()` allocates the kfifo and registers the streaming filp; a plain `cat`/`dd`
gets nothing because it opens and closes.

Record layout (`drivers/net/wireless/scsc/hip4_sampler.c:34`, `__packed`):

```c
struct hip4_record { u32 record_num; ktime_t ts; u32 record; };   /* 16 bytes */
/* record = (p1<<24)|(p2<<16)|(p3<<8)|p4  */
```

Tag map from `hip4_sampler.h`:

```
0x20 SIGNAL_CTRLTX   0x21 SIGNAL_CTRLRX   0x22 THROUG   0x25 STOP_Q   0x26 START_Q
0x27 QREF            0x28 TOFREE          0x40 PKT_TX   0x41 PKT_TX_HIP4
```

## Measured (one `TRIGGER_SCAN`, ~10 s window)

```
total records 1465
  843  p1=0x05        539  p1=0x27        25  p1=0x28      24  p1=0x03
    8  p1=0xee          8  p1=0xdd         8  p1=0x21       3  p1=0x02

p1=0x20 CTRLTX : n=6    p2=0x00 p3=0x20 p4=0x05
p1=0x21 CTRLRX : n=81,172,293,579,1020,1136,1157 (p3=0x23, p4=0x00) ; n=1458 (p3=0x23,p4=0x01) ; n=6 (p3=0x21,p4=0x05)
```

So the sampler works, but `p3/p4` are **two 16-bit words**, not the FAPI frame: this is a
counter of FAPI control traffic, not the frame contents. Deciding whether
`MLME_ADD_SCAN_REQ` went out with `ADD_SCAN_CFM SUCCESS` coming back still requires reading
`hip4.c`'s sampler call sites to learn which bytes land in those words.

`hip4_sampler_sample_fapi=Y`, `sample_int=Y`, `pkt_tx=Y`, `enable=Y` were all active.

## Reproduce

```sh
mknod /dev/hip4_0_sam_str c 244 0
(run a reader that opens and holds the fd) &
trigger a scan; the reader prints decoded records
```
`diag/btstack-scsc/hipsam2.c` is that reader.
