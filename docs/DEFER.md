# Can the second read wait?

[ArrayScope](../README.md) · [Offline reset replay](../defer.html) · [Tag and trace conventions](TAGGED.md)

After a reset, an accepted memory request still owns its tag. Can the controller avoid sending work that might be cancelled, without delaying an uninterrupted job? The optional `--defer` policy uses the programmed read and return calendars to postpone the second descriptor word. It never reads the reset schedule.

![One reset saves five clocks and a second reset costs four against eager issue](../examples/defer.svg)

## Reproduce the counterexample

From the project root with Make, a C++17 compiler, Python 3 and Node.js 18 or newer, run the commands below. Open `defer.html` locally and choose **Reset once**, then **Replay 6 and 10**. The slider selects a second reset from 7 through 36. Its left endpoint turns the second reset off. The tables show accepted transfers and control events from 93 checked runs.

```sh
make defer-check
python3 -B examples/defer.py --sweep
echo '1 2 2 1 20 101 1 1 6,10 1 2 3 5 6 7 8 1 1 1 1 -128 127 1 1 1 1 -128 127' | build/split-k --posted address 2 6,1 00001 --reshape overlap 1 --descriptor --tags 2 12 12 --defer
```

Remove `--defer` for eager issue. Then change the tag count to 1 for serial issue. For a single reset use `6` instead of `6,10` and remove the last six input numbers. Recovery counts clocks after the last reset through publication. Both replacements compute −128 × 127 = −16,256. Masks start at clock 0 and run continuously across resets.

* **Reset at 6.** Eager reads leave at 0 and 2. Both are cancelled. Deferred issue would send the second word at 6, but reset wins. The available tag takes the replacement at 8. This saves one eight-byte request and five recovery clocks.
* **Reset at 6 and 10.** That replacement read at 8 is now cancelled too. Its reply holds tag 1 until 24. The eager path frees the same tag at 19. Read grants move the last issue from 20 to 26, and the last useful reply moves from 34 to 39. After activation and operand stalls the two paths publish at 42 and 46. Each requests 32 descriptor bytes and discards two replies. **The ages of the cancelled requests explain the difference.**

## Controller and independent check

The [C++ model](../src/tagged_fetch.hpp) computes a release date only when word A transfers. With fixed latencies and no competing traffic, find the first return grant for A and for the earliest possible B. If both use the same grant, reserve the following grant for the pair's second transfer. Back up from B's target by its latency, then select the last enabled read on or before that clock. Issue only when a tag is free. A stale reply can still occupy a tag, and a spill can take a grant.

The [Python scheduler](../verify/tagged.py) tries successive reads and stops when the ordered pair of nominal service clocks changes. It compares dates independently of word order. The [trace auditor](../verify/descriptor.py) also rejects premature offers on stalled edges. The [tests](../tests/test_defer.py) compare both nominal reply clocks on 320 uninterrupted configurations and check every reset cut from 0 to 20 against an uninterrupted prefix.

Why the existing two-tag phase budget still works after the last reset:

1. Before A issues, both policies behave identically. If no second tag is available by the planned B slot, both take the next feasible read.
2. Otherwise B can move within its original return interval without skipping a return opportunity. In the shared-grant case the earlier grant may now serve only A. A is eligible there, so the pair can still use both dates. If older traffic takes that grant, both words are eligible by the next one. The activation barrier waits for all replies regardless of their order.
3. A further reset changes the outstanding requests. Recompute the budget from the actual prefix in that case. The [coarse budget](../verify/restart_bound.py) now keeps the posted response mask separate from the panel mask when independent lanes use different calendars.

The two-tag policies reserve the same 16 payload bytes. The model adds one release-clock integer and an enable flag. With mask lengths at most 32, the earliest B read is at most 32 clocks after A. Rounding up to a return grant adds at most 31 clocks and a collision adds at most 32 more. Subtracting B's delay leaves at most 95 clocks of offset. A relative countdown would fit in seven bits. Calendar lookup logic and its critical path have not been synthesized.

## Separate evaluation grid

The comparison below uses read mask `10110`, delays (6,3), (2,9) and (5,5), and return periods 5, 7, 11, 13, 17 and 19. Each period p has grants at phase f and (f + floor(p/3)) modulo p for every f. This grid was separate from the single-grant example used for development. No parameters were fitted. All three policies see the same inputs and reset clocks. Each row covers 216 configurations. Faster and slower refer to deferred issue. Negative differences save clocks.

| Reset clocks | Faster / equal / slower vs eager | Difference vs eager | Faster / equal / slower vs one tag | Difference vs one tag |
|---|---:|---:|---:|---:|
| None | 0 / 216 / 0 | 0 | 105 / 111 / 0 | −19 to 0 |
| 2 | 0 / 216 / 0 | 0 | 166 / 50 / 0 | −19 to 0 |
| 6 | 128 / 88 / 0 | −14 to 0 | 153 / 55 / 8 | −20 to +7 |
| 10 | 69 / 147 / 0 | −14 to 0 | 163 / 45 / 8 | −30 to +7 |
| 2, 6, 10 | 4 / 212 / 0 | −9 to 0 | 85 / 88 / 43 | −17 to +14 |

The grid missed the four-clock loss shown above. That case came from a separate search over pairs of resets and is now a regression. The grid alone cannot establish that deferring is always safe. The default remains eager issue.

## Stress and scope

```sh
python3 -B examples/deadline.py --sweep --descriptor --tags 2 4 1 --defer
python3 -B examples/reshape_stress.py --seed 119 --descriptor --tags 2 4 4 --defer
python3 -B examples/reshape_stress.py --seed 120 --descriptor --tags 2 9 1 --defer
python3 -B examples/reshape_stress.py --seed 121 --descriptor --tags 2 1 64 --defer
python3 -B examples/reshape_stress.py --seed 122 --descriptor --tags 2 64 64 --defer
```

The deadline sweep covered 7,776 runs. The stress seeds covered 8,192 runs and 6,175,411 clocks with no observed budget underestimate. To refresh the chart and embedded captures after reviewing model changes, run `python3 -B examples/defer.py --refresh`. These are synthetic software simulations with known periodic masks. Unpredictable memory service, RTL timing and physical measurements remain outside this experiment.
