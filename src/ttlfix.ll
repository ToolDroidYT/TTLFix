; Equivalent little-endian LLVM IR for ttlfix.bpf.c.
; Linux UAPI __sk_buff.protocol offset 16. Ethernet header 14 bytes.
target triple = "bpfel"
@LICENSE = global [4 x i8] c"GPL\00", section "license"

define i32 @ttlfix(ptr %skb) nounwind section "classifier" {
entry:
  %ip = alloca [20 x i8], align 4
  %ttl = alloca i8, align 1
  %protoaddr = getelementptr i8, ptr %skb, i64 16
  %proto = load i32, ptr %protoaddr, align 4
  %ipv4 = icmp eq i32 %proto, 8
  br i1 %ipv4, label %read, label %pass
read:
  %r = call i64 inttoptr (i64 26 to ptr)(ptr %skb, i32 14, ptr %ip, i32 20)
  %ok = icmp eq i64 %r, 0
  br i1 %ok, label %check, label %pass
check:
  %first = load i8, ptr %ip, align 4
  %ver = and i8 %first, -16
  %v4 = icmp eq i8 %ver, 64
  %ihl = and i8 %first, 15
  %valid = icmp uge i8 %ihl, 5
  %ttladdr = getelementptr i8, ptr %ip, i64 8
  %oldttl = load i8, ptr %ttladdr, align 4
  %low = icmp eq i8 %oldttl, 1
  %a = and i1 %v4, %valid
  %match = and i1 %a, %low
  br i1 %match, label %csum, label %pass
csum:
  %paddr = getelementptr i8, ptr %ip, i64 9
  %p = load i8, ptr %paddr, align 1
  %p64 = zext i8 %p to i64
  %shift = shl i64 %p64, 8
  %old = or i64 %shift, 1
  %new = or i64 %shift, 64
  %cr = call i64 inttoptr (i64 10 to ptr)(ptr %skb, i32 24, i64 %old, i64 %new, i64 2)
  %cok = icmp eq i64 %cr, 0
  br i1 %cok, label %write, label %drop
write:
  store i8 64, ptr %ttl, align 1
  %wr = call i64 inttoptr (i64 9 to ptr)(ptr %skb, i32 22, ptr %ttl, i32 1, i64 0)
  %wok = icmp eq i64 %wr, 0
  br i1 %wok, label %pass, label %drop
pass:
  ret i32 -1
drop:
  ret i32 2
}
