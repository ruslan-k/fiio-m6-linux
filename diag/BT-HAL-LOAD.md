# Stock Bluetooth HAL load gate

This is a **library-load PASS, not Bluetooth pairing or A2DP PASS**.

## Observed on the RAM-booted M6

- The unchanged stock `bluetooth.default.so` and `libbt-vendor.so` are ARM32
  Bionic libraries. Their exported module symbols are `HMI` (128 bytes) and
  `BLUETOOTH_VENDOR_LIB_INTERFACE` (16 bytes).
- The complete recursive file dependency closure contained 47 files. Staged
  49 files / 13,909,381 bytes, including the diagnostic preload and existing
  strace, under `/run/m6-bt`; every device SHA-256 matched the host.
- Used a copied stock toybox with its interpreter changed to the RAM copy of
  the stock linker. Musl is **not** used to load Android shared libraries.
- The actual device returned `M6_BT_HAL_HMI_OK_CALLBACKS_NOT_CALLED`, exit 0,
  empty stderr, without Android framework processes.
- The 106-line syscall trace contained zero radio/EFS opens, zero writable
  file opens, and zero network syscalls. Probe processes exited; the same RAM
  boot and `ro,norecovery,nosuid,nodev,noexec` system mount remained intact.

See [machine-readable evidence](evidence/bt-vendor-hal-load.json).
Vendor libraries, executable copies, full transfer manifests and raw traces
remain private; no vendor bytes or credentials are distributed here.

## Probe and tests

`hal-load-probe.c` is a small preload constructor. It sets a five-second alarm,
loads the declared HAL with `RTLD_NOW`, resolves `HMI`, and exits before the
host executable's main. It never calls HAL open/init/enable/profile callbacks.
**ELF constructors do execute**; this is not static analysis or a generally
side-effect-free loader. The syscall trace is the evidence for this run.

Native test:

```sh
python3 -m unittest discover -s diag -p test_hal_load_probe.py -v
```

The test builds real shared-library fixtures for successful lookup, missing
symbol, missing library, and a blocked constructor terminated by the alarm.
RED was observed for the missing implementation and again for the missing
constructor deadline; all four paths subsequently passed. The complete M6,
WPA and diagnostic regression run passed 45 tests, zero skips.

For the ARM preload use the existing cross compiler with `-shared -fPIC
-nostdlib -mfloat-abi=softfp -fno-stack-protector`, linking to this unit's Bionic
`libdl.so` and `libc.so`, not the cross-toolchain's Musl libraries. Stage the
verified stock dependency closure in RAM and patch only the executable copy's
interpreter. The actual invocation was:

```sh
/run/m6-bt/strace -f -qq -s 160 -o /run/m6-bt/hal-load.strace \
  -e trace=%file,%network,ioctl,%process \
  /bin/busybox env LD_LIBRARY_PATH=/run/m6-bt \
  LD_PRELOAD=/run/m6-bt/hal-load-probe.so /run/m6-bt/toybox true
```

## Remaining boundary

This proves stock HAL loadability, **not** a usable HAL callback ABI, radio
initialization, pairing, audio feeding, codec negotiation or stable streaming.
The kernel's current protocol table lacks standard HCI/L2CAP/SCO registrations;
its exact CONFIG_BT value was not recovered and must not be inferred solely
from missing runtime nodes. Reusing this existing userspace HAL is a candidate
path around the standard-kernel-interface gap, not an established A2DP fix.
No kernel rebuild, partition write, calibration copy or radio enable was used.
