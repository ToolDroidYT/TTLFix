#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
profile=${1:-release}
case "$profile" in
debug) cflags='-O0 -g' ;;
release) cflags='-O2' ;;
*)
	echo "Usage: $0 [debug|release]" >&2
	exit 2
	;;
esac
for ttl in 64 128 255; do
	output="bin/ttlfix-$ttl.bpf.o"
	if command -v clang >/dev/null && [ -f /usr/include/bpf/bpf_helpers.h ]; then
		# cflags intentionally undergo word splitting into compiler arguments.
		# shellcheck disable=SC2086
		clang $cflags -DTTLFIX_TARGET_TTL="$ttl" -target bpfel -c src/ttlfix.bpf.c -o "$output"
	else
		python3 src/build-llvm.py "$ttl" "$output"
	fi
done
cp bin/ttlfix-64.bpf.o bin/ttlfix.bpf.o
readelf -h bin/ttlfix.bpf.o
