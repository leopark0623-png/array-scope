# When an earlier response makes recovery slower

[ArrayScope](../README.md) · [Offline replay](../adversary.html) · [Single-reset timing study](FORECAST.md)

Suppose memory promises at least one return grant every two clocks. Is it safe to test a deadline by delaying each eligible response for as long as possible? With two tags and two resets, that test predicts **13 clocks** in the example below. A legal schedule needs **15**. Both publish the same signed product, −16,256.

![The reply at clock 2 lets job 1 issue B at clock 3, leaving both tags busy across reset 4](../examples/adversary.svg)

## Reproduce the miss

Extract the project ZIP and open `adversary.html` locally. Select **Extra read before reset** and **Eager**. The slider shows the tags just before each edge. Use **First miss** for the earliest publication that violates the greedy deadline, then **Worst** for the last possible publication. Each dropdown entry replays one checked C++ trace.

From the project root, use a C++17 compiler, Make, Python 3 and Node.js 18 or newer.

```sh
make adversary-check
python3 -B examples/adversary.py
python3 -B examples/adversary.py --case 5 4 4 8 3 0
python3 -B examples/adversary.py --case 5 4 4 8 3 3 --deadline 21
python3 -B examples/adversary.py --sweep
```

The six arguments are the two word delays (1–5), first reset (1–4), second reset (1–4 clocks later), grant gap G (1–4) and feedback timeout H (0–5). H=0 means eager issue. H=1 behaves like eager issue with a ready request port. The deadline counts clocks after the second reset through publication. The CLI prints the earliest violating completion and its grant string, or reports that the deadline holds within this model.

## Why greedy service misses the deadline

Word A takes one clock and B takes two. Reset wins at 1 and 4. The two tags belong to outstanding requests until their replies transfer, even across reset. A tag freed on an edge is first available on the next edge.

| Service | Grants from clock 0 through last reply | Accepted reads | Replies | Publication | Recovery |
|---|---|---|---|---:|---:|
| Greedy | `11011010101` | 0, 2, 5, 7 | 3, 6, 8, 10 | 17 | 13 |
| First miss | `111011011101` | 0, 2, 3, 6, 8 | 2, 5, 7, 8, 11 | 18 | 14 |
| Worst | `1110101011101` | 0, 2, 3, 7, 9 | 2, 6, 8, 9, 12 | 19 | 15 |

- At 2, job 1 issues A. Greedy service holds the old reply until 3. The next free tag arrives too late for B because reset intervenes at 4.
- Taking the old reply at 2 lets job 1 issue B at 3. If A stalls at 3, **both** tags now survive reset 4. A grant on reset satisfies the external service promise, but the controller cannot take a reply on that edge.
- In the worst trace, job 2 waits until 7 to issue A. At 9 it issues B while A retires on a different tag. The last receipt at 12 permits activation at 13. Two operand loads, a mesh step, a merge, an output write and publication follow.

## How the bound is computed

[The search](../verify/recovery_search.py) starts at clock zero with empty tags and a zero count of missed grants. On every clock it tries both service bits, including on reset and idle edges. A run of G zeros is illegal. The greedy control grants immediately when no response can transfer and otherwise waits until another zero would violate the gap.

At a given clock, two prefixes have identical possible futures when they agree on the issued word count, pending requests (due time, issue time, owner, word and physical tag), feedback release and consecutive zeros. The two reset times fix the current job. All request offers transfer immediately. The search keeps one prefix per state, preferring fewer denials, and records one witness per attainable publication time. This merging preserves reachability, so the table gives no probabilities.

At most two stale and two new responses remain after the final reset. A conservative search limit charges each response its full delay and grant gap, plus two issue clocks and one timeout. A nonempty frontier at the limit raises an error. Each complete prefix ends in a grant, so repeating it preserves the gap across the wrap. The longest prefix in the sweep uses 28 of the executable's 32 mask bits. Repetition after the last reply cannot change this scalar tail.

[The replay driver](../examples/adversary.py) checks offers, tag identities, owners, eligible responses, transfers, activation and publication against the C++ executable. The existing Python reference also checks the full event stream, payloads and recovery bounds. [Direct tests](../tests/test_adversary.py) bypass state merging and run every legal 13-bit prefix for the first case (610) and every legal 15-bit prefix for an equal-delay feedback case (1,597). Each prefix gets a trailing grant. Only four of the latter reach publication at 21. Stopping at 13 bits and filling the rest with grants would miss that outcome.

## Which timeout protects the worst case?

The synthetic sweep uses 20 ordered unequal delay pairs, four first resets, four spacings and four grant gaps. For each of the 1,280 scenarios, compare the maximum recovery of each policy against eager under the same grant constraint. Different schedules can realize those maxima.

| Policy | Greedy underestimates | Largest error | Worst recovery | Faster / tied / slower than eager |
|---|---:|---:|---:|---:|
| Eager | 148 | 5 | 26 | 0 / 1,280 / 0 |
| H=2 | 132 | 5 | 26 | 118 / 1,084 / 78 |
| H=3 | 153 | 4 | 25 | 196 / 968 / 116 |
| H=4 | 196 | 4 | 26 | 242 / 915 / 123 |
| H=5 | 204 | 4 | 26 | 241 / 913 / 126 |

H=3 minimizes the peak in this grid. It reduces the **Feedback helps** example from 25 to 20 clocks and increases **Feedback hurts** from 12 to 14. The default remains eager. For a fixed design, check its own worst case before choosing a timeout. The sweep makes 13,483 replay calls across five policies, including greedy, worst and distinct first misses. Some calls share the same mask.

The fixtures use a synthetic 1×2 by 2×2 job followed by two scalar replacements. The reset windows prevent any earlier output or spill. All ports except returns are always ready. Longer reset spacings, stalled requests, write traffic and different queue depths need additional state. These are software cycle counts. RTL equivalence, physical timing, resource usage and hardware throughput remain open.

To rebuild the bundled traces, run `python3 -B examples/adversary.py --write`, then `node tests/adversary.cjs --write` and `make adversary-check`.
