# Screening 02 — Uniswap v2-core (public repo screen)

- **Target:** `github.com/Uniswap/v2-core` @ commit `6a9e7c97860676e0992f22a49665760444c1cdf5`
- **Method:** read-only text scan (target code never executed) + gitleaks secret scan + manual triage of every pattern hit
- **Raw evidence:** [`evidence/uniswap-v2-core.json`](../evidence/uniswap-v2-core.json)
- **Scope honesty:** this is a screening, **not a full audit** and **not a safety guarantee**. The repo's own tests were not executed.

## Re-run

```bash
cd screening-samples   # from the 0xDhim profile repo root
git clone https://github.com/Uniswap/v2-core.git
git -C v2-core checkout 6a9e7c97860676e0992f22a49665760444c1cdf5
python3 tools/repo_screen.py ./v2-core
```

## Measured facts

| Check | Result |
|---|---|
| Text files scanned / lines | 24 files / 1,330 lines (12 `.sol`, 5 `.ts`, 4 `.json`, 2 `.yml`, 1 `.md`) |
| License | `LICENSE` present; `package.json` declares GPL-3.0-or-later |
| CI | `.github/workflows/CI.yml` present |
| Dependency manifests | `package.json` only; **zero runtime dependencies** (devDependencies only) |
| Test files | 6 |
| Solidity pragmas | `=0.5.16` ×7 (exact pin), `>=0.5.0` ×5 (interfaces, floating) |
| Secret scan | gitleaks 8.30.1: ~87.56 KB scanned, **no leaks found** |
| Pattern hits | assembly ×2, low-level call ×1, mint function ×2; delegatecall / selfdestruct / tx.origin / onlyOwner / TODO / secret-shaped: **0** |

## Triaged leads (every hit checked by hand)

1. **`contracts/UniswapV2Pair.sol:45` low-level `token.call` — false positive, correctly handled.**
   `_safeTransfer` checks `require(success && (data.length == 0 || abi.decode(data, (bool))))`,
   covering non-standard ERC-20s that return no bool. The pattern scanner
   flags it; triage clears it with the line as evidence.
2. **Assembly ×2 — both narrow and justified.**
   `UniswapV2Factory.sol:30` is `create2` pair deployment with a
   deterministic salt; `UniswapV2ERC20.sol:26` reads `chainid` for the
   EIP-712 permit domain separator. No arbitrary memory writes.
3. **Permissionless `mint` is the design, not a bug.**
   `UniswapV2Pair.sol:110` `mint(to)` is LP-token minting against deposited
   reserves, behind a `lock` reentrancy modifier, SafeMath arithmetic, and
   a permanently locked `MINIMUM_LIQUIDITY`. A scanner-only report would
   scream "anyone can mint"; triage says what is actually minted and why.
4. **Old, exactly-pinned compiler — reproducibility vs. maintenance risk.**
   `=0.5.16` makes builds reproducible but predates built-in overflow
   checks (mitigated by SafeMath) and years of compiler fixes. Anyone
   forking this today inherits that trade-off; interfaces float at
   `>=0.5.0`, so interface/implementation compiler drift is possible.
5. **Ancient dev toolchain.** `solc 0.5.16`, `mocha ^6.2.2`,
   `ethereum-waffle ^2.4.1`, `typescript ^3.7.3` — fine for a frozen
   historical artifact, a supply-chain/maintenance liability if revived
   as a living fork. No runtime dependencies keeps production surface small.
6. **Privileged role is narrow.** No `onlyOwner`; the one privileged
   address is `feeToSetter` (can set `feeTo` / rotate itself,
   `UniswapV2Factory.sol:41-49`). It cannot touch pair reserves.

## Not checked (out of screening scope)

- Economic/game-theoretic review (MEV, oracle use of cumulative prices)
- Formal verification or line-by-line audit of the AMM math
- Test execution and coverage (screening never runs target code)
- Deployed bytecode vs. this source for any specific deployment

## Verdict

A small, frozen, well-tested core with narrow privileges and no secret or
dangerous-pattern findings; the real screening output is the triage —
three scary-looking pattern classes cleared with line evidence, and the
compiler/toolchain age named as the main fork risk.
