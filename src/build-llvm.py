#!/usr/bin/env python3
"""Emit a BPF ELF from the equivalent LLVM IR using the installed LLVM C API."""
import ctypes as C
import ctypes.util
import pathlib
import sys
root = pathlib.Path(__file__).resolve().parent
target_ttl = sys.argv[1] if len(sys.argv) > 1 else "64"
output = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else root.parent / "bin" / "ttlfix.bpf.o"
if target_ttl not in {"64", "128", "255"}:
    sys.exit("Target TTL must be 64, 128, or 255")
lib = ctypes.util.find_library("LLVM-19") or ctypes.util.find_library("LLVM-17")
if not lib:
    sys.exit("LLVM shared library 19 or 17 not found; use build.sh")
L = C.CDLL(lib)
P = C.c_void_p
def bind(name, restype, *args):
    f = getattr(L, name)
    f.restype = restype
    f.argtypes = args
    return f
for suffix in ["TargetInfo", "Target", "TargetMC", "AsmPrinter"]:
    bind("LLVMInitializeBPF" + suffix, None)()
ctx = bind("LLVMContextCreate", P)()
buf, mod, err, target = P(), P(), C.c_char_p(), P()
def check(code):
    if code:
        sys.exit(err.value.decode() if err.value else "LLVM failed")
ir = (root / "ttlfix.ll").read_text()
ir = ir.replace("@ttlfix", "@ttlfix_" + target_ttl)
ir = ir.replace("or i64 %shift, 64", "or i64 %shift, " + target_ttl)
ir = ir.replace("store i8 64, ptr %ttl", "store i8 " + target_ttl + ", ptr %ttl")
encoded_ir = ir.encode()
buf = bind("LLVMCreateMemoryBufferWithMemoryRangeCopy", P, C.c_char_p, C.c_size_t, C.c_char_p)(encoded_ir, len(encoded_ir), b"ttlfix.ll")
check(bind("LLVMParseIRInContext", C.c_int, P, P, C.POINTER(P), C.POINTER(C.c_char_p))(ctx, buf, C.byref(mod), C.byref(err)))
check(bind("LLVMVerifyModule", C.c_int, P, C.c_int, C.POINTER(C.c_char_p))(mod, 2, C.byref(err)))
triple = b"bpfel"
check(bind("LLVMGetTargetFromTriple", C.c_int, C.c_char_p, C.POINTER(P), C.POINTER(C.c_char_p))(triple, C.byref(target), C.byref(err)))
tm = bind("LLVMCreateTargetMachine", P, P, C.c_char_p, C.c_char_p, C.c_char_p, C.c_int, C.c_int, C.c_int)(target, triple, b"generic", b"", 2, 0, 0)
output.parent.mkdir(parents=True, exist_ok=True)
out = str(output).encode()
check(bind("LLVMTargetMachineEmitToFile", C.c_int, P, P, C.c_char_p, C.c_int, C.POINTER(C.c_char_p))(tm, mod, out, 1, C.byref(err)))
print("Built BPF ELF using", lib)
