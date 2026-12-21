#!/usr/bin/env sh
# Build the verified local wheel cache for ONKC REL-001 checks. Run this once on a
# machine that has network access, then copy the cache to the offline machine.
#   ONKC_OFFLINE_CACHE=/path/to/cache ./offline/make-cache.sh
set -eu
: "${ONKC_OFFLINE_CACHE:?set ONKC_OFFLINE_CACHE to the cache directory}"
here=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$ONKC_OFFLINE_CACHE"
for plat in manylinux_2_28_x86_64 manylinux_2_28_aarch64 macosx_11_0_arm64 macosx_10_15_x86_64; do
  for py in 3.11 3.12 3.13; do
    python3 -m pip download --only-binary=:all: --platform "$plat" --python-version "$py" \
      -r "$here/requirements.in" -d "$ONKC_OFFLINE_CACHE" >/dev/null
  done
done
# pyshacl needs these only below Python 3.12. pip evaluates that marker with the
# running interpreter, so a 3.12+ python3 skips them; fetch them by exact pin.
python3 -m pip download --only-binary=:all: --no-deps --python-version 3.11 \
  importlib-metadata==10.2.0 lazy-importer==0.1.0 zipp==4.1.2 -d "$ONKC_OFFLINE_CACHE" >/dev/null
cd "$ONKC_OFFLINE_CACHE" && shasum -a 256 -c "$here/cache-inventory.sha256"
