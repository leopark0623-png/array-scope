# When a later grant returns first

[ArrayScope](../README.md) · [Offline comparison](../latency-order.html) · [Previous slot experiment](FREE_SLOT.md)

A one-clock delay in slot feedback can shift many later bank grants. A final cycle count hides **where** the two runs first change order. This experiment compares the same tile, step and granted lanes in each run. It also separates port backpressure from the latency selected at issue time.

## Reproduce

Use a C++17 compiler, Make, Python 3.9+ and Node.js 18+ in the extracted project directory.

```sh
python3 -B latency_order.py 1,1,5
python3 -B latency_order.py 1,1,5 --emit
make latency-order-check
```

The first command reports a reversal after phase 2. The second prints `4,3,5`, suitable for the simulator's `--latency` argument. The Make target runs the table tests, fixed-delay sweep, full trace comparisons and offline interaction checks. To refresh the embedded traces after a model change, run `python3 -B examples/order_replay.py --write` and rerun the checks.

## Follow grant 7

Open `latency-order.html` locally. Select **36 earlier**, then **First earlier response**. The plot compares acceptance clocks of 15 live grants across four tiles. Each bar shows registered minus direct. The final result must wait for stores and publication too.

Both runs use the same [signed 3 × 3 inputs](../examples/order_replay.py), 2 × 2 mesh, four banks, two cached panels and four bytes per input beat. The first two grants at 13 and 27 are cancelled at 14 and 28. Both stale replies drain before the next grant. READY stays high on the return port. The read, store and commit masks are `10`, `001` and `01`. Memory takes 24 clocks except for issues at phase 17 modulo 64, which take 60.

| Event | Direct | Registered |
| --- | ---: | ---: |
| First live issue | 51 | 52 |
| Sixth acceptance | 209 | 211 |
| Seventh issue | 209 | 211 |
| Seventh phase | 17 | 19 |
| Seventh acceptance | 269 | 235 |
| Final commit | 481 | 445 |

Elastic issue lets the next grant use the previous response edge. The seventh grant changes the gap from two clocks behind to 34 ahead. Stores and subsequent panel transfers change that lead to 36 by publication. These are corresponding grants in **two different runs**. Only one live request is outstanding within a run. All nine outputs match, including the clipped tiles.

## Change the latency table

For a grant at clock t the reply is due at D(t) = t + L[t mod P]. A table preserves due-time order exactly when each delay drops by at most one on the next clock, including across wrap. A one-clock drop gives a tie. The [table tool](../latency_order.py) identifies violations and computes the smallest pointwise increases that restore order.

At phase i every earlier phase i−k imposes a lower bound of L[(i−k) mod P] − k. Taking the maximum for 0 ≤ k < P suffices because an older copy is weaker by P. The resulting table covers the original and falls by at most one each step. Two forward passes implement that maximum with a running value that decays by one per clock. The first pass warms the periodic boundary. The second emits P entries in linear time. The tests independently evaluate every bound for 5,460 short tables.

| Phase 17 experiment | Direct commit | Registered commit |
| --- | ---: | ---: |
| Fixed 24 | 445 | 445 |
| One slow phase | 481 | 445 |
| Padded table | 619 | 619 |
| Fixed 60 | 1,021 | 1,021 |

The padded table retains 60 at phase 17 and decreases from 59 to 25 over the next 35 entries. It raises the sum of the entries by 630. This quantity measures table changes, not runtime. Padding changes the cancelled replies too, so the two live runs now start at 77 and 78. The padded schedule costs more here. It is a controlled comparison, not a proposed speedup.

Moving the slow phase through all 64 positions gives four earlier, 54 equal and six later registered commits, from −36 to +72 clocks. All 64 padded pairs tie at commit. The slow phase can change an intermediate response without affecting the final commit.

## A fixed-delay bound for one signed product

The [scalar reference](../examples/fixed_bank.py) uses −128 × 127, the same masks for reads, stores and commit, and two cancelled grants. Resets occur one clock after each of those issues. Each bank delay from 1 to 64 is tested with every single-pulse READY phase for periods 1 through 64 and every multi-pulse bit string of lengths 2 through 8. Repeated shorter patterns count separately.

With a constant positive delay, earlier grants have earlier due clocks. Both cancellations therefore leave in issue order on the first available READY edges, skipping resets. Let B be the second discard clock, g the live grant clock and L the delay. Acceptance is the first READY at or after max(B + 1, g + L). Registration can only keep g unchanged or postpone it one clock. Taking the next READY, next store and next commit are all nondecreasing operations. **For this single-grant job registration cannot advance publication.** A missed READY can still amplify a one-clock delay.

| Admission | Pairs | Later grant | Later acceptance | Later commit | Largest commit penalty |
| --- | ---: | ---: | ---: | ---: | ---: |
| First free | 162,944 | 138,718 | 11,578 | 7,053 | 34 |
| All free | 162,944 | 157,910 | 16,454 | 10,799 | 66 |

The [batch runner](../tests/free_slot.cpp) checks signed results. The reference compares both discard identities and clocks, eligibility, issue, acceptance, commit, quiet and peak occupancy. For 720 additional seeded pairs over 1 × 1, 2 × 2 and 3 × 3 jobs, 50 fixed-delay commits move later. Using order-preserving tables with the same masks gives 34 later commits in 720 pairs. None move earlier. These JSON replays also check each cycle against the independent calendar, including serial and elastic responses.

The scalar argument does not prove a bound for every tiled schedule. Port arbitration, different issue sequences and latency changes during execution are outside the table guarantee. These results describe a software model. No RTL, area, clock frequency or device measurements are implied.
