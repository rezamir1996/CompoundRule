# CompoundRule

An escalated amount has to be computed by the method the policy names.

A lease, an index-linked supply contract, a settlement schedule and a fund return all state
the same four things: a base amount, an annual rate, a term, and the amount that comes out.
The last number is the one nobody recomputes. On a base of 100,000 at 5 percent over two
years, simple escalation gives 110,000 and compound escalation gives 110,250. Both look
plausible on the page, both are arithmetic a reader can perform, and the difference is exactly
the money the document quietly loses or gains every year the term runs longer. Over ten years
at 7 percent on 250,000 the two methods are 66,788 apart.

So the method is an argument, because the method is the policy's decision and not the
document's:

```
check(case_id, text, method)     method is simple or compound
```

One deployment polices a lease that compounds and a schedule that does not, without a setup
transaction.

## What the model does and what code does

The model answers four narrow questions about one numbered document:

1. which sentence states the base amount,
2. which sentence states the annual rate,
3. which sentence states the term in years,
4. which sentence states the escalated amount.

It never computes, never applies the rate, never judges whether the amount is right. Everything
after the reading is contract code:

| step | code | what it does |
|---|---|---|
| 1 | `_units` | numbers the sentences; a document that cannot be numbered in full is refused, not trimmed |
| 2 | `_figures` | reads whole figures, canonicalises `100,000` to `100000`, reports a decimal |
| 3 | `_one_figure` | each of the four sentences must hold exactly one usable figure; two figures is `UNUSABLE` |
| 4 | `_simple_total`, `_compound_total` | compute both totals with integer arithmetic, `_round_div` rounding half up |
| 5 | `check` | compares the stated amount with both totals and names the method it matches |

## The finding, in one table

| base | rate | term | simple | compound | gap |
|---|---|---|---|---|---|
| 100,000 | 5 | 2 | 110,000 | 110,250 | 250 |
| 1,000 | 5 | 3 | 1,150 | 1,158 | 8 |
| 250,000 | 7 | 10 | 425,000 | 491,788 | 66,788 |
| 5,000 | 0 | 3 | 5,000 | 5,000 | 0 |

The same four inputs support two different "correct" totals. Only the policy knows which one
was asked for, so the contract asks, and then names the method the document actually used.

## Verdicts

| verdict | meaning |
|---|---|
| `MATCH` | the stated amount equals the total computed by the declared method |
| `WRONG_METHOD` | it equals the total computed by the other method, so the document used a convention the policy did not ask for |
| `OFF` | it equals neither, so the amount does not follow from base, rate and term |
| `NO_FIGURES` | one of the four sentences held no usable figure |
| `UNUSABLE` | the reading was broken, a sentence held two figures, a decimal was found, the base was not positive, the rate was outside 0 to 100, or the term was outside 1 to 40 years |

`is_on_method` is true only for `MATCH`. It is false for every other verdict and for an
unknown case, so a consumer that reads one boolean cannot certify an escalated amount it could
not place on a method.

## What it refuses, on purpose

It computes with whole figures and whole years only. A decimal anywhere makes the case
`UNUSABLE` instead of being rounded into an almost right answer. A base of zero makes every
method agree on zero, which certifies nothing, so it is refused. A term beyond 40 years and a
rate beyond 100 percent are refused as broken readings rather than computed.

## Deploy

```
contract file : contracts/compound_rule.py
class name    : CompoundRule
constructor   : site_label, 3 to 64 characters
```

## Write method

```
check(case_id: str, text: str, method: str) -> str
```

`case_id` is 2 to 32 characters of letters, digits, `-`, `_` or `.`, and is written once.
`method` is `simple` or `compound`, anything else is `BAD_METHOD`. `text` is 20 to 4000
characters and 60 sentences at most.

## Read methods

| method | returns |
|---|---|
| `is_on_method(case_id)` | the single boolean a downstream contract should read |
| `verdict_of(case_id)` | one of the five verdicts, `""` for an unknown case |
| `method_of(case_id)` | the method the policy asked for |
| `implied_of(case_id)` | the method the amount matches: `simple`, `compound`, `both` or `""` |
| `stated_of(case_id)` | the escalated amount exactly as printed |
| `simple_of(case_id)` | the total the contract computed with simple escalation |
| `compound_of(case_id)` | the total the contract computed with compound escalation |
| `gap_of(case_id)` | the distance between the two totals, so the cost of the wrong method is visible |
| `inputs_of(case_id)` | `b1:100000 r2:5 y3:2`, the three inputs with their sentences |
| `counts_of(case_id)` | `"110000,110250,250"`, both totals and the error against the declared method |
| `unit_count_of(case_id)` | how many sentences the document was numbered into |
| `unit_text(case_id, n)` | the exact sentence behind a number |
| `text_of(case_id)` | the document as stored |
| `case_count()` / `config()` / `site_name()` | deployment state |

## Honest limits

Whole years only, so a term of two and a half years is refused rather than interpolated. The
rate is a whole percentage, and a rate expressed in basis points is refused. Only the two
methods simple and compound exist here; a method with a mid-term indexation step would be
`OFF` until the contract knows it. The contract computes from the figures the model located,
so an input sitting in a sentence the model did not name is not used.

## Why this is deterministic

Two validators can word their reading differently and still agree, because what crosses the
boundary is a canonical signal the contract builds itself, `OK:b=1|r=2|y=3|a=4`. Disagreement
is a reading that names a different sentence for any of the four slots. The arithmetic then
runs in contract code with integers only, so the same four figures give the same two totals on
every machine, and the verdict is a pure function of the agreed reading.

## Test

```
python -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python scripts/prepare_test_sdk.py
.venv/bin/pytest tests/direct -q
```

43 direct mode tests: the two totals, the rounding, the figure reader, the year rule, a
compounded amount under a compound policy and under a simple one, a simple amount under both,
an amount that follows neither, a rounding case, a zero rate, a one year term, a ten year term
where the methods drift by 66,788, every refusal path, the validator accepting an agreeing
reading and rejecting four kinds of disagreeing one, and the views after a check. No network,
no Studio, the GenVM runs in memory.

## License

MIT
