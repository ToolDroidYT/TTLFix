# TTLFix 1.0.0

KernelSU-only, script-based module for the POCO F7 (ARM64, Android GKI 6.6). For authorized network sharing only. It uses the previously tested IPv4 classifier behavior: match TTL 1, set TTL 64 and repair the IPv4 header checksum at TC ingress. IPv6 and all other TTL values are unchanged. No SELinux changes, system overlay, custom kernel, or iptables/nftables rules.

## Installation

1. If you previously attached the manual test classifier at priority 1, inspect it using `adb shell 'su -c "tc filter show dev wlan0 ingress"'`. Only if it is the previous manual **ttlfix** classifier, remove it with `adb shell 'su -c "tc filter del dev wlan0 ingress protocol ip pref 1"'`. Do not delete Android filters or unknown filters.
2. In KernelSU Manager, use Modules > Install from storage, choose TTLFix.zip, and reboot. This is not a recovery ZIP.
3. Open the module's WebUI. Enable TTL rewriting or use the module Action button.
4. Start the hotspot while connected to a Wi-Fi network you are authorized to share. The service detects the upstream from Android's tethering dump and reconciles state approximately every 4 seconds (plus command latency).
5. Verify on the hotspot client: `ping -4 -c 10 1.1.1.1`. With ordinary IPv4 forwarding, successful modified replies normally have TTL 63. Confirm TCP/HTTPS independently.

The initial preference is OFF on a fresh installation; it persists across reboot and upgrades. If a module is already enabled, its preference remains. The manager's module enable switch is separate from the runtime preference. Use the WebUI toggle for runtime changes. The manager disable switch is observed when it creates the standard disable marker; after reboot the module's scripts are not launched.

## CLI (from CachyOS / Fish)

    adb shell 'su -c "/system/bin/sh /data/adb/modules/ttlfix/bin/ttlfixctl.sh status"'
    adb shell 'su -c "/system/bin/sh /data/adb/modules/ttlfix/bin/ttlfixctl.sh on"'
    adb shell 'su -c "/system/bin/sh /data/adb/modules/ttlfix/bin/ttlfixctl.sh off"'

Status reports the saved preference and last observed service state separately; allow a few seconds after toggling. KernelSU Manager Action toggles the preference. The daemon only attaches when Android reports an active tethered interface and a single wlan-number upstream, with an existing clsact qdisc. There is deliberately no guessed default network or cellular fallback. A Wi-Fi interface can change, and Android can remove filters; the daemon reconciles against the new state. There can be brief gaps in connectivity during transitions.

## Safety and limitations

- Only module pin `/sys/fs/bpf/ttlfix_ksu` and TC filter priority 1, handle 0x544c with the exact module label are owned. A conflicting priority is reported, never replaced. Native qdiscs and classifiers are never deleted by this module.
- It uses system `tc` and `bpftool`, already proven available on the test phone, as well as dumpsys and standard Android shell tools.
- The classifier assumes Ethernet framing for the Wi-Fi interface (confirmed by the earlier wlan0 test); if the device reports an unfamiliar interface or tethering dump format, the service waits rather than guessing. It modifies all matching IPv4 ingress on the selected Wi-Fi upstream, including phone-local packets, while tethering is active.
- The BPF program is loaded once per boot as needed; turning off detaches the filter but retains the pinned program until uninstall or reboot.
- Disable in the WebUI before uninstalling. Uninstall waits for service shutdown, removes only recognized owned resources and removes persistent state. If cleanup cannot confirm ownership or finish, it does not force-delete anything; reboot to clear ephemeral BPF attachments, then check the logs.
- Logs: `/data/adb/ttlfix-config/{load.log,pin.log,attach.log,status}`. No network telemetry or external calls. WebUI is fully local and supports KernelSU Manager's asynchronous native bridge.
- This ZIP was tested on the build host with a bytecode interpreter, mocked Android commands, and a mocked WebUI bridge (JavaScript unit test). The browser rendering test could not run because the host browser executable was missing. The earlier C classifier was device-tested, but this particular ZIP, LLVM IR-built ELF, and service lifecycle have NOT been installed/tested on a physical phone. Keep a recovery path in case root/module compatibility differs.

## Build

`src/ttlfix.bpf.c` contains the original C implementation. `src/ttlfix.ll` is equivalent little-endian LLVM IR. The included object was compiled via LLVM 19's C API because Clang and libbpf development headers were not present on the build host. It is a standard ELF64-BPF relocatable object with classifier and GPL license sections; no BTF/maps are required for this simple program.

On Arch/CachyOS:

    sudo pacman -S --needed clang llvm libbpf linux-api-headers binutils zip
    sh src/build.sh
    zip -r ../TTLFix.zip module.prop customize.sh service.sh action.sh uninstall.sh bin src webroot tests README.md

The default build uses Clang when available, otherwise Python ctypes with a suitable LLVM shared library. The bytecode interpreter test specifically targets the bundled LLVM IR build's instruction subset; it may need extension for a different compiler's output.

## Tests

    python3 tests/test_bpf.py
    python3 tests/test_controller.py
    node tests/test_bridge.cjs
    node tests/test_webui.cjs  # optional browser integration test

The optional browser integration test requires Playwright and Chromium and mocks the KernelSU bridge. It does not send any root commands. Shell scripts and JavaScript were syntax-checked. For the true kernel verifier, install the module and monitor status after enabling.

Reference: https://kernelsu.org/guide/module.html and https://kernelsu.org/guide/module-webui.html
