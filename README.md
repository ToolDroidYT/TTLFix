# TTLFix

TTLFix is a KernelSU module for little-endian ARM64 Android devices. When enabled, its IPv4 TC classifier changes packets with TTL 1 to a selected target (64, 128, or 255) and repairs the IP checksum. IPv6 and other TTL values are unchanged. Use only on networks you are authorized to share.

Device compatibility depends on the Android kernel exposing the required TC/eBPF features and the system reporting tethering interfaces in a supported format. The installer checks for ARM64; it does not restrict installation to a particular phone model.

## Tested devices

| Device | Status |
| --- | --- |
| POCO F7 | Tested |

## Install and use

Build `dist/TTLFix-v<version>.zip`, then install it in KernelSU Manager under **Modules → Install from storage** and reboot. This is not a recovery ZIP. The runtime toggle is in the module WebUI or Action button; it starts off on fresh installs and persists across reboot and upgrades. The manager's module enable switch is separate.

Choose the target TTL in the WebUI. The selection persists across reboot and updates the attached classifier within a few seconds. Start the hotspot while connected to Wi-Fi. The service follows Android's reported tethering interfaces and retries about every four seconds. To check from a hotspot client, run `ping -4 -c 10 1.1.1.1`; with ordinary IPv4 forwarding, a target of 64 normally yields replies with TTL 63. Check TCP/HTTPS too.

CLI commands:

```sh
adb shell 'su -c "/system/bin/sh /data/adb/modules/ttlfix/bin/ttlfixctl.sh status"'
adb shell 'su -c "/system/bin/sh /data/adb/modules/ttlfix/bin/ttlfixctl.sh setttl 128"'
```

Status shows the saved preference and observed service state separately; allow a few seconds after toggling.

## Screenshots

![TTLFix WebUI mobile preview in light mode](docs/screenshots/ttlfix-mobile-light.png)

See [the screenshot notes](docs/SCREENSHOTS.md) for details.

## Safety and limits

- The module only changes matching IPv4 ingress on the selected Wi-Fi upstream while tethering is active. It waits when the interface or tethering data is unfamiliar; it does not guess a network.
- It owns only its BPF pin and its specifically labeled TC filter. Conflicts are reported; Android qdiscs and filters are not removed.
- Disable TTL rewriting before uninstalling. Cleanup removes only resources it can identify as its own. Logs are under `/data/adb/ttlfix-config/`.
- The WebUI is local. The module makes no network calls or telemetry.
- The optional browser test needs Playwright and Chromium.

## Build and development

Requires pnpm, Python 3, `readelf`, and either Clang with libbpf headers or a supported LLVM shared library. `shfmt`, `shellcheck`, and `clang-format` are needed for formatting and lint scripts.

```sh
pnpm build            # release ZIP: dist/TTLFix-v<version>.zip
pnpm build:debug      # debug ZIP: dist/TTLFix-v<version>-debug.zip
pnpm format
pnpm format:check
pnpm lint
pnpm test             # core tests
pnpm test:webui       # optional Playwright test
```

Builds compile a BPF object for each supported target TTL. Clang uses `-O2` for release and `-O0 -g` for debug; the LLVM IR fallback uses one fixed profile for both. Python's standard library creates the ZIP archive.
