#!/system/bin/sh
MODDIR=${0%/*}
STATE=/data/adb/ttlfix-config
while [ "$(getprop sys.boot_completed)" != 1 ]; do
    [ -e "$MODDIR/remove" ] && exit 0
    sleep 2
done
# A successful uninstall removes state. A stale stop marker is not auto-cleared.
exec /system/bin/sh "$MODDIR/bin/ttlfixctl.sh" daemon
