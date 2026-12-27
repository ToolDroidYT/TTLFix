#!/usr/bin/env python3
"""Emit a BPF ELF from the equivalent LLVM IR using the installed LLVM C API."""
import ctypes as C
import ctypes.util
import pathlib
import sys
root = pathlib.Path(__file__).resolve().parent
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
check(bind("LLVMCreateMemoryBufferWithContentsOfFile", C.c_int, C.c_char_p, C.POINTER(P), C.POINTER(C.c_char_p))(str(root/"ttlfix.ll").encode(), C.byref(buf), C.byref(err)))
check(bind("LLVMParseIRInContext", C.c_int, P, P, C.POINTER(P), C.POINTER(C.c_char_p))(ctx, buf, C.byref(mod), C.byref(err)))
check(bind("LLVMVerifyModule", C.c_int, P, C.c_int, C.POINTER(C.c_char_p))(mod, 2, C.byref(err)))
triple = b"bpfel"
check(bind("LLVMGetTargetFromTriple", C.c_int, C.c_char_p, C.POINTER(P), C.POINTER(C.c_char_p))(triple, C.byref(target), C.byref(err)))
tm = bind("LLVMCreateTargetMachine", P, P, C.c_char_p, C.c_char_p, C.c_char_p, C.c_int, C.c_int, C.c_int)(target, triple, b"generic", b"", 2, 0, 0)
out = str(root.parent/"bin"/"ttlfix.bpf.o").encode()
check(bind("LLVMTargetMachineEmitToFile", C.c_int, P, P, C.c_char_p, C.c_int, C.POINTER(C.c_char_p))(tm, mod, out, 1, C.byref(err)))
print("Built BPF ELF using", lib)
