# Can useful reads run between two copies?

Open [Return port replay](../share.html) from the extracted [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip). Choose **Greedy · largest loss**. At clock 13, Greedy clears a cancelled read while Reserve discards a copy. Step to 14 and 15. Greedy can now issue two more reads, both cancelled by reset at 16. The reuse guard then delays the final issue until clock 33 instead of 23. Both jobs return −30,728, but one takes **37 clocks instead of 27**.

## Reproduce

From the project directory, use Make, C++17, Python 3.10 or newer and Node 18 or newer.

```sh
make build/watch build/share
printf '2 8 10111 7 16 pool double 20 1 11 1 early 1 2\n2 8 10111 7 16 pool double 20 1 11 1 greedy 1 2\n' | build/watch
python3 -B -m unittest discover -s tests -p test_share.py -v
python3 -B examples/share_study.py --check
node tests/share.cjs
```

The [capture format](GUARANTEE.md) adds two optional modes, `fill S R` and `greedy S R`. Both keep the same admission and earlier-release order as `early S R` (Reserve in the replay). Current uses the original [pair driver](PAIR.md) without a suffix. The matrix CLI and its default scheduler stay unchanged.

## What the sender knows

After two original transfers the injector must present one intact copy of each by its own deadline. It can serve other due replies in between. **Each borrowed original**, including one cancelled by reset, must have at most S awake VALID clocks with READY low. Each copy has its own identical cap. R bounds all reset clocks during the shared interval, including idle clocks. The cap on originals is an extra assumption compared with exclusive reservation. Without it, an original could occupy the port indefinitely.

- **Reserve** holds the port for copies even on idle edges.
- **Fill** can offer a due original only while the next copy is unreleased and the deadline test passes.
- **Greedy** can offer a due original whenever the test passes, including when a copy is eligible.
- **Current** uses current READY to decide which packet to offer. Its fixed-calendar feasibility check uses the known trace. It serves as a comparison with a different information budget.

The [arbiter](../src/stream.hpp) selects before sampling READY in the first three modes. It preserves the winner, payload and stall count through reset. A held original can become obsolete, but must finish its transfer. Each additional grant requires a fresh decision. An exceeded budget stops the capture with status 2.

## Why a borrowed clock is safe

At an unlocked awake clock t, assume an original starts now. Let R' be unused resets. The [grant test](../src/wire.hpp) walks the remaining copies in their fixed order.

1. Set u = t + S + 1. This is the next free clock under maximum stalls with resets omitted.
2. For each remaining copy i, set u = max(u, release of i). Refuse the grant if u + R' exceeds its first-offer deadline.
3. Advance u by S + 1 to account for that copy's handshake before considering the next copy.

Any one reset shifts a subsequent offer by at most one edge. A release can absorb some of the delay, so charge the unused budget once per deadline without adding it to the running clock. Conversely, the receiver can force S stalls on every preceding packet and spend every reset starting at the targeted offer. Thus each check is tight for that fixed suffix. A held copy cannot be preempted. If no new loan is safe, the previous reservation still works. This preserves both deadlines inductively and bounds borrowing even with an endless queue. It does not optimize publication time.

For example, take t = 0, S = 2, R' = 1 and two copies both released at 1. Deadlines 4 and 7 just fit. Tightening either by one clock rules out the loan. Only the second **presentation** must occur by 7. Its handshake can come later.

## Checks and trade-offs

The [independent Python search](../verify/share.py) forces an original on the current awake edge, then branches on every permitted reset, stall and transfer. It checks order AB, BA and both single-copy suffixes. Across [306,432 decisions](../examples/share_game.csv), including expired windows and states outside normal replay, all decisions agreed with C++. The grid spans lifetimes 1–7, both delays 1–lifetime, gap and decision offset 1–lifetime+1, S = 0–3 and R' = 0–2. The [tests](../tests/test_share.py) also vary sequence width, delays and masks, corrupt a held packet after reset, and check a service violation.

The [study](../examples/share_study.py) repeats the [8,370 synthetic INT8 jobs](GUARANTEE.md) with two slow windows, a single PE, four pooled slots and one sequence bit. The same 1,342 prefixes lacked a guarantee under all three bounded policies. Each of the other 7,028 jobs ran under all four policies. Every completed trace matched the independent bus reference, with two duplicate discards and the same signed dot product. Counts below compare publication with Reserve. Drain includes all remaining bus traffic.

| Policy | Publication clock sum | Drain clock sum | Faster | Equal | Slower |
| --- | ---: | ---: | ---: | ---: | ---: |
| Reserve | 240,880 | 276,593 | — | — | — |
| Fill | 233,655 | 269,967 | 2,733 | 3,754 | 541 |
| Greedy | 229,909 | 268,799 | 3,456 | 2,853 | 719 |
| Current | 233,656 | 269,967 | 2,732 | 3,755 | 541 |

Greedy reduces the publication sum by **4.55%** relative to Reserve, with individual changes from ten clocks saved to ten lost. Fill matches Current's publication time on 7,027 jobs and finishes one clock earlier on the other. This coincidence on a finite panel does not establish equivalence. [All paired comparisons](../examples/share.csv) use the same inputs.

For the opposite extreme choose **Greedy · largest gain**. At clock 10 READY is low. Reserve holds a copy and Greedy holds a useful read. Greedy publishes in 19 clocks and drains in 20. Reserve takes 29 for both. The replay contains four recorded comparisons selected for their extremes. These are simulated clock counts under explicit service assumptions. The model does not charge combinational delay or estimate silicon area.
