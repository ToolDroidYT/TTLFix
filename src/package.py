#!/usr/bin/env python3
"""Package a built TTLFix module without depending on a system zip command."""
import pathlib
import json
import re
import sys
import zipfile

root = pathlib.Path(__file__).resolve().parents[1]
if len(sys.argv) != 2 or sys.argv[1] not in {"release", "debug"}:
    sys.exit("Usage: package.py [release|debug]")
profile = sys.argv[1]
version = json.loads((root / "package.json").read_text())["version"]
match = re.fullmatch(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)", version)
if not match:
    sys.exit("package.json version must use numeric major.minor.patch form")
major, minor, patch = (int(part) for part in match.groups())
version_code = major * 10000 + minor * 100 + patch
suffix = "-debug" if profile == "debug" else ""
output = pathlib.Path(f"dist/TTLFix-v{version}{suffix}.zip")
if not output.is_absolute():
    output = root / output
files = [
    "module.prop",
    "customize.sh",
    "service.sh",
    "action.sh",
    "uninstall.sh",
    "bin/ttlfixctl.sh",
    "bin/ttlfix.bpf.o",
    "bin/ttlfix-64.bpf.o",
    "bin/ttlfix-128.bpf.o",
    "bin/ttlfix-255.bpf.o",
    "src/build.sh",
    "src/build-llvm.py",
    "src/package.py",
    "src/ttlfix.bpf.c",
    "src/ttlfix.ll",
    "webroot/index.html",
    "webroot/style.css",
    "webroot/app.js",
    "README.md",
    "THIRD_PARTY_NOTICES.md",
]
missing = [name for name in files if not (root / name).is_file()]
if missing:
    sys.exit("Missing build files: " + ", ".join(missing))
output.parent.mkdir(parents=True, exist_ok=True)
temporary = output.with_name(output.name + ".tmp")
try:
    with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in files:
            source = root / name
            if name in {"module.prop", "webroot/index.html"}:
                content = source.read_text().replace("@VERSION@", version)
                content = content.replace("@VERSION_CODE@", str(version_code))
                archive.writestr(name, content)
            else:
                archive.write(source, name)
    temporary.replace(output)
except Exception:
    temporary.unlink(missing_ok=True)
    raise
print(f"Packaged {len(files)} files into {output}")
