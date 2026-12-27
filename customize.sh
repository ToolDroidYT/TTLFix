#!/system/bin/sh
ui_print "TTLFix | TC/eBPF"
[ "$KSU" = true ] || abort "KernelSU required"
[ "$ARCH" = arm64 ] || abort "This build targets little-endian ARM64 Android"
[ -s "$MODPATH/bin/ttlfix.bpf.o" ] || abort "BPF object missing"
for ttl in 64 128 255; do
	[ -s "$MODPATH/bin/ttlfix-$ttl.bpf.o" ] || abort "BPF object for target TTL $ttl is missing"
	set_perm "$MODPATH/bin/ttlfix-$ttl.bpf.o" 0 0 0644
done
set_perm "$MODPATH/service.sh" 0 0 0755
set_perm "$MODPATH/action.sh" 0 0 0755
set_perm "$MODPATH/uninstall.sh" 0 0 0755
set_perm "$MODPATH/bin/ttlfixctl.sh" 0 0 0755
set_perm "$MODPATH/bin/ttlfix.bpf.o" 0 0 0644
ui_print "Install complete. Reboot, open WebUI and enable."
