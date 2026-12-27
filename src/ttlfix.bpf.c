// clang-format off: bpf_helpers.h needs Linux integer typedefs first.
#include <linux/bpf.h>
#include <linux/if_ether.h>
#include <linux/ip.h>
#include <linux/pkt_cls.h>
#include <bpf/bpf_endian.h>
#include <bpf/bpf_helpers.h>
// clang-format on

#ifndef TTLFIX_TARGET_TTL
#define TTLFIX_TARGET_TTL 64
#endif

#define TTLFIX_JOIN_INNER(left, right) left##right
#define TTLFIX_JOIN(left, right) TTLFIX_JOIN_INNER(left, right)

SEC("classifier")
int TTLFIX_JOIN(ttlfix_, TTLFIX_TARGET_TTL)(struct __sk_buff *skb) {
  struct iphdr ip;
  const int off = ETH_HLEN;
  if (skb->protocol != bpf_htons(ETH_P_IP))
    return TC_ACT_UNSPEC;
  if (bpf_skb_load_bytes(skb, off, &ip, sizeof(ip)))
    return TC_ACT_UNSPEC;
  if (ip.version != 4 || ip.ihl < 5 || ip.ttl != 1)
    return TC_ACT_UNSPEC;
  __u8 ttl = TTLFIX_TARGET_TTL;
  __be16 old = bpf_htons((ip.ttl << 8) | ip.protocol);
  __be16 new = bpf_htons((ttl << 8) | ip.protocol);
  if (bpf_l3_csum_replace(skb, off + 10, old, new, 2))
    return TC_ACT_SHOT;
  if (bpf_skb_store_bytes(skb, off + 8, &ttl, 1, 0))
    return TC_ACT_SHOT;
  return TC_ACT_UNSPEC;
}
char LICENSE[] SEC("license") = "GPL";
