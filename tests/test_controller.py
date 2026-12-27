#!/usr/bin/env python3
"""Exercise the controller with fake Android networking commands, no root required."""
import os, pathlib, subprocess, tempfile
src=pathlib.Path(__file__).resolve().parents[1]/"bin"/"ttlfixctl.sh"
with tempfile.TemporaryDirectory() as td:
    root=pathlib.Path(td); mocks=root/"mocks"; mocks.mkdir()
    state=root/"state"; net=root/"net"; net.mkdir()
    for i in ("wlan0","wlan2"): (net/i).mkdir()
    mod=root/"module"; (mod/"bin").mkdir(parents=True)
    for ttl in (64,128,255): (mod/"bin"/f"ttlfix-{ttl}.bpf.o").write_bytes(b"object")
    pin=root/"ttlfix_ksu"
    script=mod/"bin"/"ttlfixctl.sh"
    script.write_text(src.read_text().replace("/data/adb/ttlfix-config",str(state)).replace("/sys/fs/bpf/ttlfix_ksu",str(pin)).replace("/sys/class/net",str(net)).replace('case "${1:-status}" in','case "${1:-status}" in\n    once) reconcile;;'))
    (mocks/"tc").write_text('''#!/bin/sh
if [ "$1" = qdisc ]; then echo "qdisc clsact ffff:"; exit; fi
f="$MOCKDIR/$4.filters"
case "$2" in
show) [ "$FAIL_TC_SHOW" = 1 ] && exit 7; cat "$f" 2>/dev/null || :;;
add) printf '%s\\n' "filter protocol ip pref 1 bpf chain 0 handle 0x544c ttlfix_ksu:[*fsobj] direct-action id 508" >> "$f";;
del) [ "$*" = "filter del dev $4 ingress protocol ip pref 1 handle 0x544c bpf" ] || exit 99
    grep -v 'handle 0x544c ttlfix_ksu:' "$f" > "$f.tmp" || :
    mv "$f.tmp" "$f";;
*) exit 99;;
esac
''')
    (mocks/"bpftool").write_text('''#!/bin/sh
case "$2" in
load) touch "$4"; target=${3##*ttlfix-}; target=${target%.bpf.o}; echo "ttlfix_$target" > "$4.name";;
show) [ -e "$4" ] && echo "508: sched_cls name $(cat "$4.name") tag abc";;
*) exit 99;;
esac
''')
    (mocks/"dumpsys").write_text('#!/bin/sh\ncat "$MOCKDIR/dump"\n')
    (mocks/"getenforce").write_text('#!/bin/sh\necho Enforcing\n')
    for p in mocks.iterdir():p.chmod(0o755)
    env=dict(os.environ,PATH=str(mocks)+":"+os.environ["PATH"],MOCKDIR=str(root))
    def run(action, extra=None):
        return subprocess.check_output(["sh",str(script),action],env=dict(env,**(extra or {})),text=True)
    def check(state):
        assert "state="+state in run("status"),run("status")
    native="filter protocol ip pref 3 bpf chain 0 handle 0x1 native:[*fsobj] direct-action\n"
    f=root/"wlan0.filters"; f.write_text(native)
    d=root/"dump"
    def upstream(i):d.write_text("wlan2 - TetheredState - lastError = 0\nCurrent upstream interface(s): ["+i+"]\n")
    upstream("wlan0")
    run("once"); check("disabled")
    run("on"); run("once"); check("active")
    assert native in f.read_text() and "ttlfix_ksu" in f.read_text()
    assert "ttl=64" in run("status") and "ttlfix_64" in (pin.with_name(pin.name+".name")).read_text()
    invalid=subprocess.run(["sh",str(script),"setttl","12"],env=env,capture_output=True)
    assert invalid.returncode==2 and "ttl=64" in run("status")
    pin.unlink()
    subprocess.check_call(["sh",str(script),"setttl","128"],env=env)
    run("once"); check("active")
    assert "ttl=128" in run("status") and "ttlfix_128" in pin.with_name(pin.name+".name").read_text()
    subprocess.check_call(["sh",str(script),"setttl","255"],env=env)
    run("once"); check("active")
    assert "ttl=255" in run("status") and "ttlfix_255" in pin.with_name(pin.name+".name").read_text()
    # A failed tc query must not be treated as an empty filter list.
    run("once", {"FAIL_TC_SHOW":"1"}); check("error")
    assert "ttlfix_ksu" in f.read_text()
    # Android removing our filter: watcher reattaches.
    f.write_text(native); run("once"); check("active"); assert "ttlfix_ksu" in f.read_text()
    # Upstream transitions: detach previous before attaching next.
    upstream("wlan2"); run("once"); check("active")
    assert f.read_text()==native and "ttlfix_ksu" in (root/"wlan2.filters").read_text()
    d.write_text("No tethering\n"); run("once"); check("waiting")
    assert "ttlfix_ksu" not in (root/"wlan2.filters").read_text()
    upstream("wlan0"); foreign="filter protocol ip pref 1 bpf chain 0 handle 0x1 foreign:[*fsobj] direct-action\n"
    f.write_text(native+foreign); run("once"); check("conflict"); assert f.read_text()==native+foreign
    f.write_text(native); run("once"); check("active")
    run("off"); run("once"); check("disabled"); assert f.read_text()==native
    run("toggle"); run("once"); check("active")
    run("cleanup"); assert f.read_text()==native and not pin.exists()
    print("PASS: default target, target changes, toggle, attach, reattach, upstream change, waiting, priority conflict, native preservation, cleanup")
