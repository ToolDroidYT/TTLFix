# TTLFix

TTLFix is a KernelSU module that changes IPv4 packets with TTL 1 to TTL 64, 128, or 255 while Wi-Fi tethering is active. It uses TC/eBPF. IPv6 and other TTL values are unchanged.

## Why TTLFix exists

Some Wi-Fi networks prohibit sharing their connection through a phone hotspot. TTLFix was created for that situation: it changes the IPv4 TTL on tethered traffic, which can help the network treat it like traffic from the phone. It does not guarantee that tethering restrictions will be bypassed; network policies and detection methods vary.

## Download and install

Download the [TTLFix v0.1.1 release ZIP](https://github.com/ToolDroidYT/TTLFix/releases/download/v0.1.1/TTLFix-v0.1.1.zip). In KernelSU Manager, open **Modules → Install from storage**, select the ZIP, and reboot.

Enable TTLFix and choose a target TTL in its WebUI or Action button. Settings persist across reboots. The module requires a little-endian ARM64 Android device with a kernel that supports the required TC/eBPF features.

## Tested devices

- POCO F7

## WebUI preview

![TTLFix WebUI mobile preview](docs/screenshots/ttlfix-mobile-light.png)

## Build

Edit `version` in `package.json` to set the module version. Builds use it for the ZIP name, module metadata, and WebUI version label.

```sh
pnpm build          # dist/TTLFix-v<version>.zip
pnpm build:debug    # dist/TTLFix-v<version>-debug.zip
```

Use only on networks you are authorized to share.
