# When waiting one more clock saves fourteen

Two reset sequences give the same final comparison. In both, Spare adds three clocks to matrix publication and seven to joint completion. Do the same decisions explain the loss?

[Inspect a wait offline](../trace-reader.html#effects) after extracting the ZIP. The slider moves through **decisions**, skipping intervals when Spare and Eager agree. Choose **Next timing change** to jump to a decision that changes one of the three completion times.

![Joint time changes by plus seven, minus fourteen, plus seven and plus seven as the guard runs longer](../examples/retry_path.svg)

## Change one decision at a time

The [C++ reader](../src/trace_port.hpp) accepts a diagnostic cutoff through the coupled model. With `--recovery spare --guard-until T --observe-data`, it applies [Spare](RETRY_GUARD.md) on absolute reader edges before T, then uses Eager. A cutoff of zero gives Eager timing. Omit the cutoff to keep the selected guard throughout. Head supports the same experiment. Cutoffs range from 0 to 100000 inclusive, the coupled trace length limit.

Compare T with T + 1. The two simulations share their entire history before edge T and both use Eager after it. The only rule change is at T. Any subsequent timing differences can propagate through the physical ID pool, ordering, ring capacity and producer stalls. No queued reply, matrix value, mask phase or reset date is edited.

### Follow the request at edge 142

The example has four physical IDs, two live response slots, first reads of 79 clocks, retries of 77 clocks and a ready sink every seventh clock. Reader resets occur at edges 19, 67, 136 and 143.

| Observation | Switch at 142 | Switch at 143 |
|---|---:|---:|
| Issue record 1 on ID 2 at edge 142 | Yes | No |
| First retry of record 0 after reset 143 | 146 | 144 |
| Delivery of record 0 | 230 | 223 |
| Final ring append and useful issue | 258 | 248 |
| Final reply | 337 | 327 |
| Final delivery | 342 | 328 |
| Joint elapsed clocks | 343 | 329 |

Issuing at 142 consumes ID 2 until the stale reply at 219. Waiting leaves that ID available to retry record 0 on edge 144. The earlier delivery frees a ring address for record 2 and allows the producer to resume. The last reply becomes available ten clocks earlier. The sink sees a reply no earlier than the following edge. Grants at 328, 335 and 342 turn the ten-clock difference into fourteen clocks of elapsed time.

### What if Spare stays active afterward?

Use the alternative diagnostic flag `--allow-edge 142` with Spare to lift the guard on edge 142 alone. This permits an otherwise eligible issue and never overrides capacity, reset or ID checks. The coupled model accepts one edge from 0 through 99999. This flag and the cutoff are mutually exclusive.

| Policy after 142 | Issue at 142 | Wait at 142 | Change from waiting |
|---|---:|---:|---:|
| Eager | 343 | 329 | −14 |
| Spare | 378 | 343 | −35 |

With Spare afterward, issuing at 142 delays the next useful retry of record 1 from 176 to 215. ID 2 remains occupied until 219. Another stale request returns on 214, making its ID available on 215. The delivery of record 1 moves from 258 to 293. The last ring append shifts by the same 35 clocks.

The report calls the three changes with the original policy afterward `guarded`. Each comparison changes only one decision relative to the full guard. **Do not sum these effects.** Several interventions can change the same later request. For example, overriding any one of edges 138 through 142 individually adds 35 clocks. The five comparisons measure overlapping effects.

### Add up the changes with Eager afterward

Of 42 waits, only four change an endpoint when introduced in chronological order. The first differing admission is at 91. It changes internal traffic without changing completion times.

| Additional wait at edge | Fate if issued | Matrix change | Joint change | Joint clocks after |
|---:|---|---:|---:|---:|
| 95 | Stale reply | +3 | +7 | 343 |
| 142 | Stale reply | −10 | −14 | 329 |
| 166 | Delivered | +3 | +7 | 336 |
| 173 | Delivered | +7 | +7 | 343 |

Those changes sum to +3 and +7. Keeping only reset 67 gives 22 waits, of which just one, at edge 89, changes an endpoint. It delays the useful reply for record 1 from 166 to 167. The registered output misses grant 167 and must wait for 174. Both examples have the same net loss. Only the longer example includes a wait that saves time.

## Reproduce the comparison

Use the [reset reducer inputs](RESET_SUBSET.md) and add `--path`. Run these commands from the project directory with Python 3.10+, Make, C++17 and Node.js.

```sh
make build/coupled
python3 examples/reset_subset.py reduce --path spare 4 79 77 0000001 19 67 136 143 > build/spare-path.json
python3 examples/reset_subset.py check build/spare-path.json
python3 examples/reset_subset.py reduce --path head 4 89 33 001 35 46 76 83 124 141 > build/head-path.json
python3 examples/reset_subset.py check build/head-path.json
make retry-path-check
```

The original `shortest` field still gives the shortest subset with the same rankings. The optional `interventions.shortest` adds a stricter test. The [analyzer](../verify/retry_path.py) keeps steps changing matrix publication, last delivery or joint completion under either suffix. In order, it compares the record, the original attempt's fate, the three guarded change signs and the direction of every shift in append, useful issue, useful reply, delivery and all three completion times with Eager afterward. A stale request returns after cancellation. A discarded request returns before cancellation but loses its buffered result. Each step in `steps` transitions from the state at the same index in `states` to the next one.

| Policy | Ranking alone | Ranking and timing effects |
|---|---|---|
| Spare | 67 | 19, 67, 136, 143 |
| Head | 35, 76, 83 | 46, 76, 83, 124, 141 |

The comparison ignores absolute dates, magnitudes and steps with no endpoint change. It establishes agreement on the listed observations. It cannot prove identical internal state or a unique cause. Effects depend on which decisions are already active. Neither diagnostic uses a deployable prediction of the next reset.

## Why the sweep can skip clocks

Start with cutoff zero. Find the first edge where the verified trace differs from the fully guarded trace. By determinism, every earlier cutoff that has yet to be tested must give the same run, since neither policy made a different decision there. Extend the cutoff just past this edge, verify the full prefix including that decision and repeat. Each extension adds exactly one wait. Verify the final trace against the full guard and check that all deltas sum to the endpoint difference.

The main example needs 44 simulations for the prefix sweep including both endpoints and 42 single-edge overrides, in addition to subset enumeration. [Tests](../tests/test_retry_path.py) also run all 344 cutoffs from 0 through 343 and compare full traces between successive waits. Every simulation passes through the independent issue ledger, signed product checks and producer clock checks. The optional analysis costs two simulations plus two per wait for each ranking match, so large delays and many matches can be expensive. The eight-reset bound still applies. These results use synthetic software traces. Hardware timing remains unverified.
