#!/usr/bin/env python3
"""Token/contract screening (pre-audit) — stdlib only, read-only.

Reads live chain state over JSON-RPC: bytecode presence/size, ERC-20
metadata, owner()/paused() if exposed, and EIP-1967 proxy slots.
It never sends a transaction and needs no key.

Usage:
  python3 tools/token_screen.py --rpc https://ethereum-rpc.publicnode.com \
      --address 0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48

This is a screening, not a full audit and not a safety guarantee.
"""
import argparse, hashlib, json, sys, time, urllib.request

# function selectors
SEL = {
    "name": "06fdde03", "symbol": "95d89b41", "decimals": "313ce567",
    "totalSupply": "18160ddd", "owner": "8da5cb5b", "paused": "5c975abb",
    "implementation": "5c60da1b", "admin": "f851a440",
}
# EIP-1967 slots
SLOT_IMPL = "0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc"
SLOT_ADMIN = "0xb53127684a568b3173ae13b9f8a6016e243e63b6e8ee1178d6a717850b5d6103"
SLOT_BEACON = "0xa3f0ad74e5423aebfd80d3ef4346578335a9a72aeaee59ff6cb3582b35133d50"

_id = 0
def rpc(url, method, params):
    global _id; _id += 1
    body = json.dumps({"jsonrpc": "2.0", "id": _id, "method": method, "params": params}).encode()
    last = None
    for attempt in range(4):  # public RPCs rate-limit; back off and retry
        try:
            req = urllib.request.Request(url, data=body, headers={
                "Content-Type": "application/json", "Accept-Encoding": "identity",
                "User-Agent": "0xDhim-screening/1.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                out = json.load(r)
            break
        except Exception as e:
            last = e
            time.sleep(1.5 * (attempt + 1))
    else:
        raise last
    if "error" in out:
        raise RuntimeError(f"{method}: {out['error']}")
    return out["result"]

def call(url, addr, selector):
    try:
        return rpc(url, "eth_call", [{"to": addr, "data": "0x" + selector}, "latest"])
    except Exception:
        return None

def dec_string(hexdata):
    if not hexdata or hexdata == "0x":
        return None
    raw = bytes.fromhex(hexdata[2:])
    if len(raw) >= 64:  # ABI dynamic string: offset, length, bytes
        length = int.from_bytes(raw[32:64], "big")
        return raw[64:64 + length].decode("utf-8", "replace")
    return raw.rstrip(b"\x00").decode("utf-8", "replace")  # bytes32 style

def dec_uint(hexdata):
    if not hexdata or hexdata == "0x":
        return None
    return int(hexdata, 16)

def dec_addr(hexdata):
    if not hexdata or hexdata == "0x" or int(hexdata, 16) == 0:
        return None
    return "0x" + hexdata[-40:]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rpc", required=True)
    ap.add_argument("--address", required=True)
    a = ap.parse_args()
    addr = a.address.lower()

    block = int(rpc(a.rpc, "eth_blockNumber", []), 16)
    chain_id = int(rpc(a.rpc, "eth_chainId", []), 16)
    code = rpc(a.rpc, "eth_getCode", [addr, "latest"])
    code_bytes = (len(code) - 2) // 2 if code and code != "0x" else 0

    result = {
        "tool": "0xDhim token_screen.py v1 (screening, not a full audit)",
        "chain_id": chain_id, "block_number": block, "address": addr,
        "has_code": code_bytes > 0, "bytecode_size_bytes": code_bytes,
        "bytecode_sha256": hashlib.sha256(bytes.fromhex(code[2:])).hexdigest() if code_bytes else None,
        "erc20": {
            "name": dec_string(call(a.rpc, addr, SEL["name"])),
            "symbol": dec_string(call(a.rpc, addr, SEL["symbol"])),
            "decimals": dec_uint(call(a.rpc, addr, SEL["decimals"])),
            "total_supply_raw": dec_uint(call(a.rpc, addr, SEL["totalSupply"])),
        },
        "owner": dec_addr(call(a.rpc, addr, SEL["owner"])),
        "paused": (lambda v: None if v is None else bool(v))(dec_uint(call(a.rpc, addr, SEL["paused"]))),
        "proxy": {
            "eip1967_implementation": dec_addr(rpc(a.rpc, "eth_getStorageAt", [addr, SLOT_IMPL, "latest"])),
            "eip1967_admin": dec_addr(rpc(a.rpc, "eth_getStorageAt", [addr, SLOT_ADMIN, "latest"])),
            "eip1967_beacon": dec_addr(rpc(a.rpc, "eth_getStorageAt", [addr, SLOT_BEACON, "latest"])),
            "implementation_fn": dec_addr(call(a.rpc, addr, SEL["implementation"])),
            "admin_fn": dec_addr(call(a.rpc, addr, SEL["admin"])),
        },
    }
    ts, dec = result["erc20"]["total_supply_raw"], result["erc20"]["decimals"]
    if ts is not None and dec is not None:
        result["erc20"]["total_supply_human"] = ts / (10 ** dec)
    flags = []
    if not result["has_code"]:
        flags.append("NO_CODE: address has no bytecode (EOA or self-destructed)")
    if result["proxy"]["eip1967_implementation"] or result["proxy"]["implementation_fn"]:
        flags.append("UPGRADEABLE_PROXY: logic can be replaced by the admin/owner — trust assumption")
    if result["owner"]:
        flags.append("OWNER_SET: privileged owner() present — check what it can do in source")
    if result["paused"]:
        flags.append("PAUSED_NOW: paused() returns true")
    result["flags"] = flags
    print(json.dumps(result, indent=2))
    return 0

if __name__ == "__main__":
    sys.exit(main())
