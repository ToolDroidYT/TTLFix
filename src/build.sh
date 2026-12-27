#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
if command -v clang >/dev/null && [ -f /usr/include/bpf/bpf_helpers.h ]; then
    clang -O2 -g -target bpfel -c src/ttlfix.bpf.c -o bin/ttlfix.bpf.o
else
    python3 src/build-llvm.py
fi
readelf -h bin/ttlfix.bpf.o
