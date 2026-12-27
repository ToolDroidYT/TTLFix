#!/system/bin/sh
# Only the service reconciles kernel state. UI/Action atomically change config.
MODDIR=$(cd "${0%/*}/.." && pwd)
PATH=/system/bin:/system_ext/bin:/vendor/bin:/product/bin:/data/adb/ksu/bin:$PATH
export PATH
umask 077
STATE=/data/adb/ttlfix-config
PIN=/sys/fs/bpf/ttlfix_ksu
PREF=1
HANDLE=0x544c
mkdir -p "$STATE" || exit 1

running() {
	pid=$(cat "$STATE/pid" 2>/dev/null) || return 1
	case "$pid" in '' | *[!0-9]*) return 1 ;; esac
	kill -0 "$pid" 2>/dev/null || return 1
	[ "$(cat "$STATE/bootid" 2>/dev/null)" = "$(cat /proc/sys/kernel/random/boot_id 2>/dev/null)" ] || return 1
	tr '\000' ' ' <"/proc/$pid/cmdline" 2>/dev/null | grep -Fq "$MODDIR/bin/ttlfixctl.sh daemon"
}
enabled() { [ "$(cat "$STATE/enabled" 2>/dev/null)" = 1 ]; }
target_ttl() {
	value=$(cat "$STATE/ttl" 2>/dev/null) || value=64
	case "$value" in 64 | 128 | 255) printf '%s\n' "$value" ;; *) printf '64\n' ;; esac
}
set_enabled() {
	printf '%s\n' "$1" >"$STATE/enabled.$$" &&
		mv -f "$STATE/enabled.$$" "$STATE/enabled"
}
set_ttl() {
	case "$1" in 64 | 128 | 255) ;; *) return 1 ;; esac
	printf '%s\n' "$1" >"$STATE/ttl.$$" &&
		mv -f "$STATE/ttl.$$" "$STATE/ttl"
}
status_write() {
	printf 'state=%s\nupstream=%s\nattached=%s\ndetail=%s\n' "$1" "$2" "$3" "$4" >"$STATE/status.$$" &&
		mv -f "$STATE/status.$$" "$STATE/status"
}
# Restrict to Android Wi-Fi interface names; nothing from dumpsys is executed.
valid_iface() {
	case "$1" in wlan[0-9]*) case "${1#wlan}" in *[!0-9]*) return 1 ;; *) return 0 ;; esac ;; *) return 1 ;; esac
}
filters() { tc filter show dev "$1" ingress 2>/dev/null; }
owned() {
	listing=$(filters "$1") || return 2
	printf '%s\n' "$listing" | awk '$1=="filter" && $2=="protocol" && $3=="ip" && $4=="pref" && $5=="1" && $0 ~ /handle 0x544c ttlfix_ksu:\[\*fsobj\]/ {found=1} END {exit !found}'
}
occupied() {
	listing=$(filters "$1") || return 2
	printf '%s\n' "$listing" | awk '$1=="filter" && $2=="protocol" && $3=="ip" && $4=="pref" && $5=="1" {found=1} END {exit !found}'
}
pinned_ttl() {
	bpftool prog show pinned "$PIN" >"$STATE/pin.log" 2>&1 || return 1
	name=$(awk '$2=="sched_cls" { for (i=1;i<=NF;i++) if ($i=="name") { print $(i+1); exit } }' "$STATE/pin.log")
	case "$name" in
	ttlfix | ttlfix_64) printf '64\n' ;;
	ttlfix_128) printf '128\n' ;;
	ttlfix_255) printf '255\n' ;;
	*) return 1 ;;
	esac
}
detach_except() {
	# Never delete qdiscs, whole priorities, or unrecognized handles.
	for p in /sys/class/net/wlan*; do
		[ -e "$p" ] || continue
		i=${p##*/}
		valid_iface "$i" || continue
		[ "$i" = "$1" ] && continue
		if ! filters "$i" >/dev/null; then
			[ ! -e "$p" ] && continue
			return 1
		fi
		if owned "$i"; then
			tc filter del dev "$i" ingress protocol ip pref "$PREF" handle "$HANDLE" bpf >/dev/null 2>&1 || return 1
			if owned "$i"; then return 1; else [ "$?" -eq 1 ] || return 1; fi
		else
			[ "$?" -eq 1 ] || return 1
		fi
	done
	return 0
}
upstream() {
	# Tethering dump is authoritative, not the default route (Android policy routing).
	dump=$(dumpsys -t 4 tethering 2>/dev/null) || return 1
	printf '%s\n' "$dump" | grep -q ' - TetheredState - lastError = 0' || return 1
	candidate=$(printf '%s\n' "$dump" | sed -n 's/^[[:space:]]*Current upstream interface(s): \[\(wlan[0-9][0-9]*\)\][[:space:]]*$/\1/p' | head -n 1)
	valid_iface "$candidate" || return 1
	[ -e "/sys/class/net/$candidate" ] || return 1
	printf '%s\n' "$candidate"
}
reconcile() {
	if ! command -v tc >/dev/null || ! command -v bpftool >/dev/null; then
		status_write error - no "System tc or bpftool not found"
		return
	fi
	if [ -e "$MODDIR/disable" ] || [ -e "$MODDIR/remove" ] || [ -e "$STATE/stop" ] || ! enabled; then
		if detach_except ""; then
			status_write disabled - no "TTL rewriting is off"
		else status_write error - unknown "Could not remove owned filter"; fi
		return
	fi
	ttl=$(target_ttl)
	iface=$(upstream) || iface=
	if ! detach_except "$iface"; then
		status_write error - unknown "Could not remove old owned filter"
		return
	fi
	if [ -z "$iface" ]; then
		status_write waiting - no "Start Wi-Fi tethering"
		return
	fi
	if [ -e "$PIN" ]; then
		loaded_ttl=$(pinned_ttl) || {
			status_write error "$iface" unknown "Unexpected pinned program"
			return
		}
		if [ "$loaded_ttl" != "$ttl" ]; then
			if ! detach_except "__ttlfix_no_iface__"; then
				status_write error - unknown "Could not detach the previous target"
				return
			fi
			rm -f "$PIN" || {
				status_write error "$iface" no "Could not replace pinned program"
				return
			}
			[ ! -e "$PIN" ] || {
				status_write error "$iface" no "Could not replace pinned program"
				return
			}
		fi
	fi
	if owned "$iface"; then
		if [ -e "$PIN" ]; then
			status_write active "$iface" yes "Owned classifier attached; target TTL $ttl"
			return
		fi
		tc filter del dev "$iface" ingress protocol ip pref "$PREF" handle "$HANDLE" bpf >/dev/null 2>&1 || {
			status_write error "$iface" unknown "Could not replace an unpinned classifier"
			return
		}
		if owned "$iface"; then
			status_write error "$iface" unknown "Could not replace an unpinned classifier"
			return
		else
			[ "$?" -eq 1 ] || {
				status_write error "$iface" unknown "Could not verify classifier removal"
				return
			}
		fi
	else
		[ "$?" -eq 1 ] || {
			status_write error "$iface" unknown "Could not inspect ingress filters"
			return
		}
	fi
	if occupied "$iface"; then
		status_write conflict "$iface" no "Priority 1 occupied; remove only your previous manual filter"
		return
	else
		[ "$?" -eq 1 ] || {
			status_write error "$iface" unknown "Could not inspect ingress filters"
			return
		}
	fi
	qdiscs=$(tc qdisc show dev "$iface" 2>/dev/null) || {
		status_write error "$iface" no "Could not inspect traffic-control qdiscs"
		return
	}
	if ! printf '%s\n' "$qdiscs" | grep -q 'qdisc clsact '; then
		status_write waiting "$iface" no "Waiting for Android clsact"
		return
	fi
	if [ ! -e "$PIN" ]; then
		obj="$MODDIR/bin/ttlfix-$ttl.bpf.o"
		if [ ! -s "$obj" ]; then
			status_write error "$iface" no "BPF object for target TTL $ttl is missing"
			return
		fi
		if ! bpftool prog load "$obj" "$PIN" type classifier >"$STATE/load.log" 2>&1; then
			status_write error "$iface" no "BPF load failed; see load.log"
			return
		fi
	fi
	loaded_ttl=$(pinned_ttl) || {
		status_write error "$iface" no "Unexpected pinned program"
		return
	}
	if [ "$loaded_ttl" != "$ttl" ]; then
		status_write error "$iface" no "Unexpected pinned program"
		return
	fi
	if ! tc filter add dev "$iface" ingress protocol ip pref "$PREF" handle "$HANDLE" bpf da object-pinned "$PIN" >"$STATE/attach.log" 2>&1; then
		status_write error "$iface" no "TC attachment failed; see attach.log"
		return
	fi
	if owned "$iface"; then
		status_write active "$iface" yes "Owned classifier attached; target TTL $ttl"
	else
		status_write error "$iface" unknown "Attachment identity not confirmed"
	fi
}
case "${1:-status}" in
on) set_enabled 1 && printf 'Enabled; service will reconcile shortly.\n' ;;
off) set_enabled 0 && printf 'Disabled; service will reconcile shortly.\n' ;;
toggle) if enabled; then
	set_enabled 0
	echo Disabled
else
	set_enabled 1
	echo Enabled
fi ;;
setttl)
	if [ "$#" -ne 2 ] || ! set_ttl "${2:-}"; then
		echo "Usage: ttlfixctl.sh setttl 64|128|255" >&2
		exit 2
	fi
	printf 'Target TTL set to %s; service will reconcile shortly.\n' "$2"
	;;
status)
	if enabled; then echo enabled=1; else echo enabled=0; fi
	printf 'ttl=%s\n' "$(target_ttl)"
	if [ -r "$STATE/status" ]; then cat "$STATE/status"; else
		status_write waiting - no "Waiting for service"
		cat "$STATE/status"
	fi
	if running; then echo service=running; else echo service=stopped; fi
	printf 'selinux=%s\n' "$(getenforce 2>/dev/null || echo Unknown)"
	;;
daemon)
	# service.sh starts one instance per boot; guard against a second invocation.
	if running; then exit 0; fi
	cat /proc/sys/kernel/random/boot_id >"$STATE/bootid"
	echo $$ >"$STATE/pid"
	trap 'detach_except ""; rm -f "$STATE/pid"; exit 0' TERM INT HUP
	while [ -d "$MODDIR" ] && [ ! -e "$STATE/stop" ] && [ ! -e "$MODDIR/remove" ]; do
		reconcile
		sleep 4
	done
	detach_except ""
	rm -f "$STATE/pid"
	;;
cleanup)
	set_enabled 0
	touch "$STATE/stop"
	# Let service finish its current reconciliation before deleting the pin.
	n=0
	while running && [ "$n" -lt 15 ]; do
		sleep 1
		n=$((n + 1))
	done
	if running; then
		echo "Service still running; reboot before final cleanup" >&2
		exit 1
	fi
	detach_except "" || exit 1
	if [ -e "$PIN" ]; then
		pinned_ttl >/dev/null || exit 1
		rm -f "$PIN" || exit 1
	fi
	rm -f "$STATE/enabled" "$STATE/ttl" "$STATE/status" "$STATE/pid" "$STATE/bootid" "$STATE/stop" "$STATE/load.log" "$STATE/pin.log" "$STATE/attach.log"
	rmdir "$STATE" 2>/dev/null || :
	;;
*)
	echo "Usage: ttlfixctl.sh on|off|toggle|setttl 64|128|255|status|daemon|cleanup" >&2
	exit 2
	;;
esac
