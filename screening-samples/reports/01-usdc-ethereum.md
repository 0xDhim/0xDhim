# Screening 01 — USDC on Ethereum (live token/contract screen)

- **Target:** `0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48` (Ethereum mainnet, chain 1)
- **Measured at block:** 26,759,351 (2 Jan 2027)
- **Method:** read-only JSON-RPC (`eth_getCode`, `eth_call`, `eth_getStorageAt`), no key, no transaction
- **Raw evidence:** [`evidence/usdc-ethereum.json`](../evidence/usdc-ethereum.json)
- **Scope honesty:** this is a screening, **not a full audit** and **not a safety guarantee**.

## Re-run

```bash
cd screening-samples   # from the 0xDhim profile repo root
python3 tools/token_screen.py \
  --rpc https://eth-mainnet.public.blastapi.io \
  --address 0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48
```

Block number and total supply will differ on re-run (live chain); the flags
below are the reproducible part.

## Measured facts

| Check | Result |
|---|---|
| Bytecode present | yes, **2,186 bytes**, sha256 `c1bcd4dc…219b4` |
| ERC-20 name / symbol / decimals | `USD Coin` / `USDC` / 6 |
| Total supply | 46,579,020,503.47 USDC at measurement block |
| `owner()` | `0xfcb19e6a322b27c06842a71e8c725399f049ae3a` (privileged owner set) |
| `paused()` | `false` (not paused at measurement block) |
| EIP-1967 implementation/admin/beacon slots | all empty |
| `implementation()` / `admin()` calls | revert / not exposed to a random caller |

## Triaged leads (what this means, labelled as inference)

1. **Privileged control exists — by design, but it is a trust assumption.**
   An `owner()` is set and a `paused()` switch exists, so some party can
   pause transfers and exercise owner powers. For a regulated stablecoin
   that is expected; for a buyer screening an unknown token, this exact
   pair of facts is the first thing to price in.
2. **Empty EIP-1967 slots do NOT prove "not upgradeable".** The bytecode is
   only 2,186 bytes — far too small to contain a full ERC-20 + pause +
   owner implementation — which is proxy-shaped. This contract predates
   EIP-1967 conventions, so the standard slots are empty while the design
   is still a proxy. A screening that only checks EIP-1967 and declares
   "immutable" would be wrong; this report flags it instead.
3. **Supply is issuer-controlled.** 46.58B USDC outstanding against an
   owner/pause privilege set means supply changes are an issuer decision,
   not a contract invariant. Screenings must say so plainly.

## Not checked (needs source-level audit, out of screening scope)

- Verified source vs. deployed bytecode match
- Full privilege map (minter roles, blacklister, upgrader) in source
- Reserve/attestation claims (off-chain, cannot be screened on-chain)
- Historical admin transactions

## Verdict

No surprise red flags for a known regulated stablecoin; the screening value
here is the *method*: privilege facts measured live, proxy-shape inferred
honestly despite empty standard slots, and unchecked areas named instead
of implied clean.
