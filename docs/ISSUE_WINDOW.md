# Pricing the first read into a five-clock issue policy

Can a controller trained with its own lookup delay beat immediate issue when the memory schedule changes? **The training gain reverses on shifted inputs.** Open [Five decisions](../issue_window.html) from the extracted ZIP. Select **9-cycle loss**, then switch between Training and Shifted. The policy stays fixed.

## A one-clock choice that costs nine

Family 11, input 1, uses flight A and READY B. At the original phase, immediate and trained both take 27 cycles. After rotating only the latency pattern, immediate takes 18 and trained still takes 27. To isolate the first read, force a load of an all-zero word on the shifted job. That also takes 18.

| Shifted input | Request 2 issued | Due | Transferred | Collected | Last collection |
|---|---:|---:|---:|---:|---:|
| Immediate | 4 | 5 | 5 | 10 | 15 |
| Forced zero word | 5 | 7 | 7 | 7 | 15 |
| Trained 0x00000200 | 6 | 12 | 14 | 14 | 24 |

At clock 5 the trained controller sees slot 0 and READY high. Row 1 selects bit 9, the only set bit. Deferring the second request changes its flight from two clocks to six relative to the forced load. Its reply reaches a closed receiver. Request 3 transfers at 8 but waits until 15 for ordered collection. Request 4 now issues at 15, becomes due at 21 and transfers at 24. The same three final clocks apply to all policies.

## Hardware budget in the model

The [C++ controller](../src/issue_window.hpp) receives an enable pin chosen per family before the job, plus one 32-bit word. If disabled, issue immediately whenever legal. Otherwise, request the word on the first issue decision after the final reset. Hold any eligible issue on that edge. The register becomes valid one clock later. Response service and ordered collection continue during the read.

Five consecutive clocks consume one row each, including blocked clocks. Each row uses six bits. The bit number from the least significant end is
`6 * row + 2 * (slot + 1) + READY`, with slot −1 for no offer. A set bit defers a legal issue. Eligibility always gates the grant. Bits 30 and 31 must be zero. Once the window ends, the controller issues whenever eligible. The table uses no future READY, observed history or explicit latency input. The C++ test harness logs each decision separately from the single modeled data register.

The [driver](../tests/preview.cpp) accepts the existing binary fixture in hex with lead zero and four bytes, most significant byte first. Use `--window` to load, or `--bypass` with a zero payload to skip the read. An enabled zero word still consumes the initial edge.

## Exact search within this budget

[Path search](../verify/issue_window.py) enumerates each job's legal issue and defer choices. A path fixes bits only on eligible rows. Each job has at most 32 paths. After the fifth row, run to completion with immediate grants. Drop paths slower than that job's immediate baseline. Join paths for the four training inputs only when no bit must be both zero and one. Use the cheapest remaining cost per job as an optimistic lower bound.

Every fixed word generates one path per input. Conversely, a consistent join reproduces those paths by induction on the row, with all unconstrained bits clear. Minimize total completion cycles. Break ties by preferring bypass, then fewer set bits, then the smaller unsigned word. The no-loss constraint applies only to the four training inputs. It can reject a larger aggregate gain that penalizes one input.

The [second search](../tests/test_issue_window.py) branches by simultaneous eligible pin groups at each clock. It compares the winning words and cost vectors on all 120 families under both timing assumptions. Both searches use the Python queue transitions. The [experiment](../examples/window_study.py) also checks C++ decisions against a Python simulation and compares every parsed run with explicit deferral replay, including signed results and the wire and store audits.

## Controlled comparison

Train separately for each [family](PREVIEW.md) of two flight patterns crossed with two READY masks. Freeze before evaluation. Keep the reset prefix, receiver and all other settings fixed. Rotate the repeating flight pattern forward by one sample from the first decision, then populate the 64-entry table. In 24 families this only swaps training flights. Exclude them from the shifted test. The samples are synthetic and correlated.

* **Immediate** grants every legal issue.
* **Indexed** reuses the [prefetch controller](PORT.md) at lead zero. Its tree, storage and original objective differ. It provides context for the older design.
* **Warm fit** assumes the register is already valid when optimizing. Deployment still pays for the first read. The five rows consequently run one clock later.
* **Delay only** selects bypass or an enabled zero word on training data under the same no-loss rule. This separates a useful initial pause from useful table entries.
* **Cold fit** includes the initial read in the search and uses the same deployment hardware as warm fit.

| Total job cycles | All training, 480 | Matched training, 384 | Shifted, 384 |
|---|---:|---:|---:|
| Immediate | 12,816 | 10,178 | 10,280 |
| Indexed | 13,948 | 11,049 | 11,028 |
| Warm fit | 13,122 | 10,463 | 10,520 |
| Delay only | 12,766 | 10,128 | 10,325 |
| Cold fit | 12,714 | 10,079 | 10,380 |

Cold fit enables 19 of 120 families, eight with a zero word. Relative to immediate it saves cycles in 45 training jobs, ties 435 and loses none by construction. On shifted jobs it wins four, ties 335 and loses 45. Even relative to delay only, it saves 52 cycles on all training jobs and costs 55 extra on shifted jobs. The matched training column uses only the same 96 families as the shifted column.

The [CSV](../examples/issue_window.csv) uses zero-based family and input indices. Inputs 0 through 3 are A/A, A/B, B/A and B/B. Delta is cold fit minus immediate. The indexed exit column distinguishes a pruned leaf, missing observation key and eligibility mismatch. Across 480 training runs these account for 61, 382 and 37 exits respectively. A missing key identifies a divergence from the stored paths. It does not prove which earlier decision caused it.

## Reproduce

From the project root with C++17, Python 3.10+ and Node.js 18+ run

```sh
make -j4 all build/preview
python3 -B -m unittest discover -s tests -p test_issue_window.py
python3 -B examples/window_study.py --check
python3 -B examples/window_study.py --capture 11 > build/window11.json
node tests/issue_window.cjs
```

Capture includes the issue log as row, offered slot, READY, eligibility and action. Row −1 loads and −2 uses immediate control. L, W, I, B and G denote load, wait, issue, blocked and immediate control. Families 6, 11, 14, 42 and 103 also include per-request issue, due, transfer and collection clocks for immediate, forced zero and cold fit. The viewer shows these three runs. Forced zero always reads, including when the separate delay-only optimizer chooses bypass.

This experiment assumes the family is known in advance. It excludes policy selection and provisioning costs, physical timing, area and power. A bounded software model does not establish an RTL result. The no-loss rule cannot guarantee safety against a change in traffic. A deployment decision needs a separate validation set and a test set that stays untouched until the policy is frozen.
