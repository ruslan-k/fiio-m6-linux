# Keeping GabagoolOS synchronized with upstream

## Layout and policy

Use a pinned upstream Git commit plus a small, ordered M6 patch stack. The
upstream source stays in its own working tree with original history. Do not
vendor the full Rockbox tree into this repository or mix it into legacy
`player/`. The outer repository tracks the M6 boot/rootfs/hardware code,
`gabagool/upstream.lock`, and `gabagool/patches/series` plus mail-format patches.
The patch list currently carries two simulator fixes. Keep those
upstreamable fixes separate from upcoming M6-specific target patches.

Prefer new target-specific files and narrowly scoped build/source-selection
hooks over changes to upstream UI/audio/library code. Put M6-only changes in
small logical commits. Keep upstreamable fixes separate and submit them
upstream when appropriate; drop a local patch only after confirming the fix is
present upstream. The existing DECON adapter lives outside the upstream tree;
future integration must carry any necessary source changes in the patch stack
with license notices and compatible terms.

```
SmallGaps/gabagoolOS main
        |
        +-- pinned pristine commit (upstream.lock)
                |
                +-- M6-only patch 1
                +-- M6-only patch 2
                +-- ... (patches/series)
                         |
                         +-- hosted M6 ARM build (future)
```

## Check for updates

From the outer repository root:

```sh
./gabagool/sync-upstream.sh check
```

Prints the current pin, upstream main SHA and a comparison link if different.
Nothing is downloaded or installed on the player. The pristine reference
simulator still builds with `build-upstream.sh`, now using the same lock file
and a per-pin source directory; an old `source/` checkout is left untouched.

## Prepare the current M6 source or test a newer upstream

Use a new directory whose parent exists:

```sh
mkdir -p "$HOME/m6-build/gabagoolos"
./gabagool/sync-upstream.sh prepare "$HOME/m6-build/gabagoolos/port-current" pinned
./gabagool/sync-upstream.sh prepare "$HOME/m6-build/gabagoolos/port-next" latest
# Or supply an exact 40-character candidate commit instead of latest.
```

The helper fetches full reachable Git history, rejects non-descendant
candidates, creates a local `m6-port` branch on the chosen upstream base,
records that base in `refs/m6/upstream-base`, and applies the ordered patches
with `git am --3way`. It never changes the lock or pushes anything.
It refuses an existing destination. A failed fetch or patch leaves the new
directory for diagnosis; choose another new directory to retry.

When upstream changes overlap the M6 port, review the conflict in the scratch
checkout, resolve it and use `git am --continue`. Because the helper stops at
the first conflicting patch, manually apply all subsequent series entries in
order with `git am --3way`; or abort and restart with a corrected stack. Set
a local Git author identity if needed before continuing. Do not blindly
choose ours/theirs. Upstream history rewrites require separate review rather
than bypassing the ancestry check.

## Export/update the patch series and pin

After finishing or updating the M6 commits in the scratch checkout:

```sh
port="$HOME/m6-build/gabagoolos/port-next"
base=$(git -C "$port" rev-parse refs/m6/upstream-base)
git -C "$port" log --oneline "$base"..HEAD
git -C "$port" diff --stat "$base"..HEAD
out=$(mktemp -d)
git -C "$port" format-patch --no-signature --zero-commit -o "$out" "$base"..HEAD
# Review the output; copy the intended .patch files into gabagool/patches/.
# Replace patches/series with the exact filenames in numeric order.
# Remove obsolete patches from the outer repo with git rm.
printf '%s\n' "$base" > gabagool/upstream.lock
```

Use a clean, linear stack (no merge commits), one logical change per commit.
When adding the first native port commits, prepare the pinned tree rather
than the latest candidate. Verify that a **fresh** prepare from the new lock
reproduces the intended source tree (`git rev-parse HEAD^{tree}`), and test it;
commit lock and patch changes together on a separate update branch and open
a review PR. Never automatically bump the lock to whatever main points at.

## Validation before merging an upstream update

- Host-only simulator: music, audiobook library, chapters and resume.
- Native ARM32/musl build and ELF/codec/plugin checks when available.
- M6 RAM-only display, input, headphone audio, and audiobook regression gates
  from the migration PR; no automatic deployment.
- Review changed hardware assumptions, new upstream OTA/USB/power/network
  hooks, GPL compatibility and licenses.
- Record upstream old/new SHAs, patch changes, tests, and known failures in the PR.

Rolling back is a normal revert of the lock+patch update commit, then a fresh
prepare. The old firmware and CompásOS rollback remain separate. No firmware
flashing, recovery partition modification, BCB change or kernel rebuild is
part of upstream synchronization.
