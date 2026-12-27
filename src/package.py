#!/usr/bin/env python3
"""Package a built TTLFix module without depending on a system zip command."""
import pathlib
import sys
import zipfile

root = pathlib.Path(__file__).resolve().parents[1]
if len(sys.argv) != 2:
    sys.exit("Usage: package.py OUTPUT.zip")
output = pathlib.Path(sys.argv[1])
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
            archive.write(root / name, name)
    temporary.replace(output)
except Exception:
    temporary.unlink(missing_ok=True)
    raise
print(f"Packaged {len(files)} files into {output}")
