# GabagoolOS on the FiiO M6 (experimental)

Migration from CompásOS to Rockbox/GabagoolOS. See
[the migration design](../docs/gabagoolos-m6-migration.md).

## Verified host-only simulator (not M6 firmware)

From the repository root, using Podman and the ordered patches:

```sh
mkdir -p "$HOME/m6-build/gabagoolos/sim-ubuntu"
./gabagool/sync-upstream.sh prepare "$HOME/m6-build/gabagoolos/port-pinned" pinned
podman build -t localhost/m6-gabagool-host:22.04 -f gabagool/Containerfile.host-sim gabagool
podman run --rm --security-opt label=disable \
  -v "$HOME/m6-build/gabagoolos:/work:rw" -w /work/sim-ubuntu \
  localhost/m6-gabagool-host:22.04 bash -lc '\
    ../port-pinned/tools/configure --target=hibyr1 --type=s && \
    make -B -C /work/port-pinned/tools bmp2rb convbdf codepages && \
    make -j8 && make install && test -x ./rockboxui'
```

If the checkout already exists, do not rerun `prepare`; it refuses an existing
destination. Host generators bundled with upstream need rebuilding inside Ubuntu
22.04 because their binary requires a newer glibc. On the host, run the result
from the `sim-ubuntu` build directory with `RBSIM_CTL=<scratch FIFO>
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy ./rockboxui`. Send `down 240 100`,
`sleep 150`, `up 240 100`, `sleep 700`, `dump` to the FIFO and inspect
`simdisk/dump_*.bmp`; quit in a separate transaction. The verified Home → Music
screen transition and clean shutdown prove simulator input/rendering, **not**
playback or any ARM hardware support. The original `build-upstream.sh` is a
pristine host build without these patches and requires local SDL development
headers.

## Experimental M6 display transport

Compile-only check using the frozen toolchain (no linking or hardware access):

```sh
arm-buildroot-linux-musleabihf-gcc -std=c11 -O2 -Wall -Wextra -Werror \
  -Iplayer/src/hardware/display -c gabagool/m6_display.c \
  -o /tmp/m6-gabagool-display.o
```

The new API takes RGB565 rectangles and submits them via the existing
ION/DECON double-buffer implementation. It is not wired into Rockbox,
and the compile check above has been exercised with the frozen ARM32 cross-compiler;
the object is ARM EABI but was neither linked nor run on M6. Hardware activation
requires a dedicated RAM-only sandbox and the acceptance gates in the design.
Do not run it alongside the existing display owner, and do not flash anything.

## Upstream synchronization

The single upstream pin is [upstream.lock](upstream.lock). M6-specific Rockbox
changes belong in the ordered [patch stack](patches/series), not a copied
upstream source tree. Check for changes and prepare an isolated candidate:

```sh
./gabagool/sync-upstream.sh check
./gabagool/sync-upstream.sh prepare "$HOME/m6-build/gabagoolos/port-next" latest
```

The destination must not exist and its parent must exist. See the full
[upstream synchronization workflow](UPSTREAM.md) for patch export, conflict
resolution, reproducibility checks and rollback. The patch stack currently
contains host-only portability/input fixes; it does **not** implement the native
ARM M6 target.
