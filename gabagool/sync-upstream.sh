#!/bin/sh
# Host-only upstream integration. Never touches a device, existing checkout or lock.
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
url=https://github.com/SmallGaps/gabagoolOS.git
pin=$(cat "$here/upstream.lock")
die() { printf '%s\n' "$*" >&2; exit 1; }
valid_sha() { [ "${#1}" -eq 40 ] && case "$1" in *[!0-9a-f]*) return 1;; *) return 0;; esac; }
valid_sha "$pin" || die 'Invalid upstream.lock'
usage() { die "Usage: $0 check | prepare NEW_DIRECTORY [pinned|latest|COMMIT_SHA]"; }
[ "$#" -gt 0 ] || usage
case "$1" in
check)
    [ "$#" -eq 1 ] || usage
    latest=$(git ls-remote --exit-code "$url" refs/heads/main | cut -f1)
    valid_sha "$latest" || die 'Could not resolve upstream main'
    printf 'Pinned:   %s\nUpstream: %s\n' "$pin" "$latest"
    if [ "$pin" = "$latest" ]; then
        echo 'Already current.'
    else
        printf 'Review: https://github.com/SmallGaps/gabagoolOS/compare/%s...%s\n' "$pin" "$latest"
    fi
    exit 0
    ;;
prepare)
    [ "$#" -ge 2 ] && [ "$#" -le 3 ] || usage
    ;;
*) usage;;
esac
dest=$2
requested=${3:-pinned}
case "$requested" in pinned|latest) ;; *) valid_sha "$requested" || usage;; esac
# Validate the ordered patch list before any network operation.
while IFS= read -r patch || [ -n "$patch" ]; do
    case "$patch" in ''|\#*) continue;; esac
    case "$patch" in *[!a-zA-Z0-9._-]*|.*) die "Invalid patch name: $patch";; esac
    case "$patch" in *.patch) ;; *) die "Expected .patch: $patch";; esac
    [ -f "$here/patches/$patch" ] && [ ! -L "$here/patches/$patch" ] ||
        die "Missing or symlinked patch: $patch"
done < "$here/patches/series"
[ ! -e "$dest" ] && [ ! -L "$dest" ] || die 'Destination exists; choose a new directory.'
mkdir -- "$dest"
dest=$(CDPATH= cd -- "$dest" && pwd)
git init -q "$dest"
git -C "$dest" remote add origin "$url"
# Full reachable history deliberately retained for ancestry checks and 3-way application.
git -C "$dest" fetch --no-tags origin "$pin"
case "$requested" in
pinned) candidate=$pin;;
latest)
    git -C "$dest" fetch --no-tags origin refs/heads/main
    candidate=$(git -C "$dest" rev-parse FETCH_HEAD);;
*)
    git -C "$dest" fetch --no-tags origin "$requested"
    candidate=$(git -C "$dest" rev-parse FETCH_HEAD)
    [ "$candidate" = "$requested" ] || die 'Fetched SHA mismatch';;
esac
valid_sha "$candidate" || die 'Invalid candidate SHA'
git -C "$dest" merge-base --is-ancestor "$pin" "$candidate" ||
    die 'Candidate does not descend from pin; review upstream history manually.'
git -C "$dest" switch -q -c m6-port "$candidate"
git -C "$dest" update-ref refs/m6/upstream-base "$candidate"
# One mail-format patch per commit; leave git-am conflicts for manual resolution.
while IFS= read -r patch || [ -n "$patch" ]; do
    case "$patch" in ''|\#*) continue;; esac
    printf 'Applying %s\n' "$patch"
    if ! git -C "$dest" -c user.name='M6 port integration' \
        -c user.email='m6-port@localhost' -c core.hooksPath=/dev/null \
        am --3way --committer-date-is-author-date "$here/patches/$patch"; then
        printf 'Patch conflict in %s. Resolve with git am --continue, or git am --abort.\n' "$dest" >&2
        exit 1
    fi
done < "$here/patches/series"
printf 'Upstream base: %s\nPatched HEAD:  %s\nCheckout: %s\n' \
    "$candidate" "$(git -C "$dest" rev-parse HEAD)" "$dest"
echo 'Review and test before changing upstream.lock or exporting patches.'
