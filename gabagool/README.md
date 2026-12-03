# GabagoolOS on the FiiO M6 (experimental)

Migration from CompásOS to Rockbox/GabagoolOS. See
[the migration design](../docs/gabagoolos-m6-migration.md).

## Host-only baseline

Install the upstream Rockbox simulator build prerequisites (C/C++ compiler,
make, git, Perl, Python, SDL development headers and upstream tool dependencies).
From the repository root:

```sh
./gabagool/build-upstream.sh "$HOME/m6-build/gabagoolos" fetch
./gabagool/build-upstream.sh "$HOME/m6-build/gabagoolos" sim
```

Run the printed rockboxui path from its build directory. Use disposable test
audio in its local simdisk. The script builds the upstream **R1 simulator**,
not an M6 executable.

## Experimental M6 display transport

Compile-only check using the frozen toolchain (no linking or hardware access):

```sh
arm-buildroot-linux-musleabihf-gcc -std=c11 -O2 -Wall -Wextra -Werror \
  -Iplayer/src/hardware/display -c gabagool/m6_display.c \
  -o /tmp/m6-gabagool-display.o
```

The new API takes RGB565 rectangles and submits them via the existing
ION/DECON double-buffer implementation. It is not wired into Rockbox,
and the compile check above has not been executed here. Hardware activation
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
resolution, reproducibility checks and rollback. The patch stack is currently
empty; the native Rockbox port still needs implementation.
