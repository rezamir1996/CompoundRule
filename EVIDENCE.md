# CompoundRule evidence

Everything below was read back from the deployed contract on GenLayer Studio, not copied
from a local run.

## Deployment

```
contract address : 0x39aF1126948CdE365E2B650831d0632b0FBe01Ea
owner            : 0x74b60694EfBBCF6B5F78240Ed61139282b4C17A9
class name       : CompoundRule
constructor arg  : site_label = leases
deploy tx        : 0xc2d63fc2f0ce849d05ebd1fb432e3fae98d2f66a789474a775a4c6c117b04f57
status           : FINALIZED
```

The calldata decodes to `args -> ["leases"]`. The contract code stored with the transaction
is 22734 bytes with CRLF line endings, which is the repository file 22151 bytes plus one
carriage return per line and minus the final newline. Content is the same code the direct
mode tests run against.

## State right after deployment

```
site_name()  -> leases
config()     -> leases|0 cases
case_count() -> 0
```

## Three checks, three verdicts

Each check was a separate write transaction from the owner account and each one is FINALIZED.
`c1` and `c2` read the same document under different policies; `c3` reads a different amount.

| case | tx | policy | stated | verdict | `is_on_method` | implied | simple | compound | gap | counts |
|---|---|---|---|---|---|---|---|---|---|---|
| `c1` | `0x4d13636c43119eceaea7bb4d440406505d7e4a874742218dd29897a2ddef596c` | `compound` | `110250` | `MATCH` | `true` | `compound` | `110000` | `110250` | `250` | `110000,110250,0` |
| `c2` | `0x0e8cabd58db2c49d23a7d88686b81be08f373ce09b317e527eeaa03a8e96bf20` | `simple` | `110250` | `WRONG_METHOD` | `false` | `compound` | `110000` | `110250` | `250` | `110000,110250,250` |
| `c3` | `0x9874ab2a9d34f0526a0b25192925f2b2c5f05e58c8e4628fbe60eb5b8d99f515` | `compound` | `111000` | `OFF` | `false` | `""` | `110000` | `110250` | `250` | `110000,110250,750` |

### `c1` and `c2` are the same document under two policies

```
The base amount under the lease is 100,000.
The annual escalation rate is 5 percent.
The term runs for 2 years.
The escalated amount is 110,250.
```

```
inputs_of(c1) -> b1:100000|r2:5|y3:2
simple_of(c1) -> 110000
compound_of(c1) -> 110250
```

Under a compound policy (`c1`) the document is `MATCH`. Under a simple policy (`c2`) the same
document is `WRONG_METHOD`, because 110,250 is what compounding produces and the policy asked
for simple escalation. Nothing about the document changed; only the argument did. That is the
point of putting the policy in the transaction.

### Why `c3` is `OFF`

The third document states 111,000. That is neither 110,000 (simple) nor 110,250 (compound), so
it does not follow from base, rate and term at all:

```
verdict_of(c3)  -> OFF
implied_of(c3)  -> ""
stated_of(c3)   -> 111000
counts_of(c3)   -> 110000,110250,750
unit_text(c3,4) -> the escalated amount is 111,000
```

The error against the declared method is stored, 750, and the exact sentence the finding points
at can be read back from the chain.

### Deployment state after the three checks

```
case_count() -> 3
config()     -> leases|3 cases
```

Each case keeps its own policy, its stated amount, both computed totals and the three inputs,
so a later reader can re-derive every verdict from the contract alone.

## How to reproduce

Reads, no transaction:

```
python scripts/read_state.py 0x39aF1126948CdE365E2B650831d0632b0FBe01Ea verdict_of c2
python scripts/read_state.py 0x39aF1126948CdE365E2B650831d0632b0FBe01Ea implied_of c2
python scripts/read_state.py 0x39aF1126948CdE365E2B650831d0632b0FBe01Ea simple_of c2
python scripts/read_state.py 0x39aF1126948CdE365E2B650831d0632b0FBe01Ea compound_of c2
python scripts/read_state.py 0x39aF1126948CdE365E2B650831d0632b0FBe01Ea gap_of c2
```

The contract is also readable in the explorer with no script, at
`https://explorer-studio.genlayer.com/address/0x39aF1126948CdE365E2B650831d0632b0FBe01Ea`.

Any of the three transactions can be verified independently at
`https://explorer-studio.genlayer.com/tx/<hash>`.

## Deterministic boundary

The model reading is not the compared value. Both leader and validators run the same prompt,
each builds its own canonical signal from what it located, `OK:b=1|r=2|y=3|a=4`, and only that
string crosses the boundary. A validator that names a different sentence for any of the four
slots, or a reading that should be `UNUSABLE`, rejects.

The arithmetic never involves a model. `_simple_total` computes `base * (100 + rate * years)`
over 100 and `_compound_total` compounds `100 + rate` once per year, both with `_round_div`,
which is integer division rounded half up. Same inputs, same totals, on every machine.

## Local checks on the same files

```
43 passed in 23.70s           pytest tests/direct -q
Lint passed (3 checks)        genvm-lint check contracts/compound_rule.py
No type errors found          genvm-lint typecheck contracts/compound_rule.py
Methods: 17 (16 view, 1 write)
```

Repository files at the time of the run: `contracts/compound_rule.py` 22151 bytes,
`tests/direct/test_compound_rule.py` 16948 bytes, both ASCII only.
