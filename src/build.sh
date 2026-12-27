#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
profile=${1:-release}
case "$profile" in
    debug) cflags='-O0 -g' ;;
    release) cflags='-O2' ;;
    *) echo "Usage: $0 [debug|release]" >&2; exit 2 ;;
esac
if command -v clang >/dev/null && [ -f /usr/include/bpf/bpf_helpers.h ]; then
    # cflags intentionally undergo word splitting into compiler arguments.
    # shellcheck disable=SC2086
    clang $cflags -target bpfel -c src/ttlfix.bpf.c -o bin/ttlfix.bpf.o
else
    python3 src/build-llvm.py
fi
readelf -h bin/ttlfix.bpf.o
