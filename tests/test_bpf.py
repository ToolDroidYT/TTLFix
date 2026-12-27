#!/usr/bin/env python3
"""Interpret the bundled TTLFix BPF variants for basic packet behavior.
Models only the helpers used by this program; not a replacement for kernel verification.
"""
import struct
from pathlib import Path
obj=Path(__file__).resolve().parents[1]/"bin"/"ttlfix.bpf.o"
def load_instructions(path):
    raw=path.read_bytes()
    assert raw[:6]==b'\x7fELF\x02\x01' and struct.unpack_from('<H',raw,18)[0]==247
    shoff=struct.unpack_from('<Q',raw,40)[0]
    shsize,shnum,stridx=struct.unpack_from('<HHH',raw,58)
    sections=[struct.unpack_from('<IIQQQQIIQQ',raw,shoff+i*shsize) for i in range(shnum)]
    st=sections[stridx]; names=raw[st[4]:st[4]+st[5]]
    sec={names[s[0]:].split(b'\0',1)[0].decode():raw[s[4]:s[4]+s[5]] for s in sections}
    assert sec['license']==b'GPL\0'
    return [struct.unpack_from('<BBhi',sec['classifier'],i) for i in range(0,len(sec['classifier']),8)]
ins=load_instructions(obj)
MASK=(1<<64)-1
def checksum(b):
    total=sum(int.from_bytes(b[i:i+2],'big') for i in range(0,len(b),2))
    while total>>16: total=(total&65535)+(total>>16)
    return (~total)&65535
def run(packet,protocol=8,fail=0,program=None):
    program=program or ins
    mem=bytearray(2048); r=[0]*11; r[1]=100; r[10]=1024
    struct.pack_into('<I',mem,116,protocol)
    pc=0; calls=[]
    while True:
        op,regs,off,imm=program[pc]; d=regs&15; s=regs>>4; pc+=1
        if op==0xbf:r[d]=r[s]
        elif op==0xbc:r[d]=r[s]&0xffffffff
        elif op==0xb7:r[d]=imm&MASK
        elif op==0xb4:r[d]=imm&0xffffffff
        elif op==0x61:r[d]=struct.unpack_from('<I',mem,r[s]+off)[0]
        elif op==0x79:r[d]=struct.unpack_from('<Q',mem,r[s]+off)[0]
        elif op==0x69:r[d]=struct.unpack_from('<H',mem,r[s]+off)[0]
        elif op==0x71:r[d]=mem[r[s]+off]
        elif op==0x63:struct.pack_into('<I',mem,r[d]+off,r[s]&0xffffffff)
        elif op==0x6b:struct.pack_into('<H',mem,r[d]+off,r[s]&0xffff)
        elif op==0x7b:struct.pack_into('<Q',mem,r[d]+off,r[s]&MASK)
        elif op==0x73:mem[r[d]+off]=r[s]&255
        elif op==0x07:r[d]=(r[d]+imm)&MASK
        elif op==0x64:r[d]=((r[d]&0xffffffff)<<imm)&0xffffffff
        elif op==0x74:r[d]=(r[d]&0xffffffff)>>imm
        elif op==0x57:r[d]&=imm&MASK
        elif op==0x54:r[d]=(r[d]&0xffffffff)&(imm&0xffffffff)
        elif op==0x44:r[d]=((r[d]|imm)&0xffffffff)
        elif op==0x4c:r[d]=((r[d]|r[s])&0xffffffff)
        elif op==0xdc:r[d]=((r[d]&255)<<8)|((r[d]>>8)&255)
        elif op==0x47:r[d]|=imm&MASK
        elif op==0x67:r[d]=(r[d]<<imm)&MASK
        elif op==0x55:
            if r[d]!=(imm&MASK):pc+=off
        elif op==0x15:
            if r[d]==(imm&MASK):pc+=off
        elif op==0x16:
            if (r[d]&0xffffffff)==(imm&0xffffffff):pc+=off
        elif op==0x56:
            if (r[d]&0xffffffff)!=(imm&0xffffffff):pc+=off
        elif op==0xa6:
            if (r[d]&0xffffffff)<(imm&0xffffffff):pc+=off
        elif op==0xc6:
            if ((r[d]&0xffffffff)^0x80000000)<((imm&0xffffffff)^0x80000000):pc+=off
        elif op==0x05:pc+=off
        elif op==0x2d:
            if r[d]>r[s]:pc+=off
        elif op==0x18:r[d]=(imm&0xffffffff)|((program[pc][3]&0xffffffff)<<32);pc+=1
        elif op==0x85:
            calls.append(imm); _,offset,ptr,length,flags=r[1:6]
            ret=0
            if imm==fail:ret=-1
            elif imm==26:
                if offset+length>len(packet):ret=-1
                else:mem[ptr:ptr+length]=packet[offset:offset+length]
            elif imm==10:
                assert flags==2 and offset==24
                old=int.from_bytes(ptr.to_bytes(2,'little'),'big')
                new=int.from_bytes(length.to_bytes(2,'little'),'big')
                cs=int.from_bytes(packet[offset:offset+2],'big')
                val=(~cs&65535)+(~old&65535)+new
                while val>>16:val=(val&65535)+(val>>16)
                packet[offset:offset+2]=((~val)&65535).to_bytes(2,'big')
            elif imm==9:packet[offset:offset+length]=mem[ptr:ptr+length]
            else:raise AssertionError(imm)
            r[0]=ret&MASK
            r[1:6]=[0]*5
        elif op==0x95:return r[0]&0xffffffff,calls
        else:raise AssertionError(hex(op))
def packet(ttl,proto=6,first=0x45):
    h=bytearray(20); h[0]=first; h[2:4]=b'\x00\x14'; h[8]=ttl; h[9]=proto
    h[12:20]=bytes([192,0,2,1,198,51,100,2])
    h[10:12]=checksum(h).to_bytes(2,'big')
    return bytearray(14)+h
for proto in (1,6,17,47):
    p=packet(1,proto); original=p[:]
    assert run(p)==(0xffffffff,[26,10,9])
    assert p[22]==64 and checksum(p[14:])==0
    assert all(original[i]==p[i] for i in range(len(p)) if i not in (22,24,25))
for ttl in (0,2,64,255):
    p=packet(ttl); old=p[:]; assert run(p)==(0xffffffff,[26]) and p==old
for p,proto in ((packet(1),0x86dd),(packet(1,first=0x44),8),(packet(1,first=0x65),8),(bytearray(15),8)):
    old=p[:]; assert run(p,proto)[0]==0xffffffff and p==old
assert run(packet(1),fail=10)[0]==2
assert run(packet(1),fail=9)[0]==2
for target in (128,255):
    variant=load_instructions(obj.with_name(f"ttlfix-{target}.bpf.o"))
    p=packet(1)
    assert run(p,program=variant)==(0xffffffff,[26,10,9])
    assert p[22]==target and checksum(p[14:])==0
print(f"PASS: {len(ins)} BPF instructions; TTL match, checksum, non-match, truncation, helper failure")
