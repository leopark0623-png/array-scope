# When should a read wait?

[Issue replay](../launch.html) · [Grid data](../examples/launch.csv) · [Model contract](MODEL.md)

A read issued on an odd clock spends four clocks in flight in the opening example. An even clock costs one. Issuing term 4 at clock 23 makes it due at 27. Waiting until 24 makes it due at 25. With only two slots, an early choice changes when many later reads can start.

## Reproduce the comparison

From the project directory, run the commands below. Open `launch.html` locally and use **Next defer** or step one clock at a time. Each track uses the same time scale. Clock numbers start at zero. Term numbers start at one.

```sh
make all
python3 -B examples/launch_study.py --capture 432 greedy > greedy.json
python3 -B examples/launch_study.py --capture 432 best > best.json
python3 -B examples/launch_study.py --capture 242 best > reset.json
python3 -B examples/launch_study.py --check
python3 -B -m unittest discover -s tests -p test_launch.py -v
node tests/launch.cjs
```

The [generator](../examples/launch_study.py) passes synthetic signed inputs and the chosen deferrals to the C++ simulator. It checks each run against the Python wire, reuse, residency and store models, verifies the signed answer, checks lower bounds at every index and requires the predicted completion edge. Every comparison keeps the same trace before the final job's issue window.

| Viewer case | Terms | Immediate clocks | Lower bound | Best replay | What to inspect |
|---|---:|---:|---:|---:|---|
| 432 | 32 | 114 | 84 | 84 | Skip odd clocks 23 through 79. Both answers are −77,441. |
| 242 | 8 | 43 | 29 | 30 | Reset at 10 flushes one buffered reply. Delay the second read from 16 to 17 and it transfers at 18 instead of 22. |
| 2 | 8 | 25 | 20 | 24 | The lower bound leaves four clocks unresolved. |
| 324 | 8 | 19 | 19 | 19 | Constant one-clock flight. No deferrals needed. |

Cases 0–431 follow the CSV in file order. They cross four flight patterns (1/4, 4/1, 2/6/1, 1/1), three response-ready masks (1, 10, 1100), extra reset off/8/10, reuse guards of 2/4/7 clocks, 0/1 sequence bits and fixed/rotating priority. Flight is indexed by **issue clock** and readiness by **service clock**, both from clock zero. All runs reset at zero. Case 432 is a separate longer example with rotating priority, guard 2, zero sequence bits, mask 1 and flight 1/4.

In the grid, **284** replays save 1–13 clocks and **148** tie, including all 108 constant-flight cases. The lower bound equals the optimum in **401** cases. The remaining 31 differ by 1–4 clocks. The search visits 704,641 states across the grid, at most 7,297 in one case. The CSV records earlier reservations in `prior`, buffered replies discarded on reset in `flushed`, and absolute deferral clocks in `holds`. Sixty-four pairs discard a buffered reply.

## Why transfer order matters

In case 432, the first two issues at 17 and 18 transfer at 21 and 19 respectively. Term 2 waits in its slot until 22 because term 1 collects at 21. Its two-clock guard has already elapsed by 22, so the slot can issue again on that edge. Using the transfer at 21 as the first release would predict 23 and exclude a legal schedule. The [constant-flight analysis](ROTATION.md) relies on FIFO returns.

## A lower bound for variable flight

The [timing model](../verify/launch.py) covers one tag, two reservation slots, a single output, one bank round per term, one response lane, no echoes and no explicit compute stalls. The pre-reset history is fixed. For a K-term job here, reload takes K/2 clocks after the last reset at z. Start at the later of z + 1 + K/2 and the last earlier transfer, including drops. A final drop can share an edge with issue. A buffered reply flushed at reset has already transferred and still contributes a reuse deadline.

Use zero-based indices for the following three sequences. Compute them in order at each index j.

1. **Issue I[j].** Take the maximum of the start edge, the previous issue plus one and C[j−2] when available. Collection frees a credit before issue. There are P = 2 × 2^bits keys. With h prior reservations and h + j ≥ P, at least h + j + 1 − P earlier uses must have cleared their guards to issue again. Take the P-th latest entry in the chronological list of h prior transfer times followed by T[0..j−1], add the guard, and include that constraint. Counting expired uses relaxes the choice of specific key.
2. **Chronological transfer T[j].** For each i from 0 to j, consider every integer launch edge s ≥ I[i]. Sort the due times s + flight[s mod period]. Among the first j + 1 transfers at most i can belong to launches before I[i]. The rest need distinct edges, so the due time at sorted index j − i is a lower bound, even when later requests overtake earlier ones. Enumerating K − i + max(flight) edges suffices because subsequent edges are already later than the first K − i candidates' due times. Take the maximum over i and the previous transfer plus one, then advance to the next ready edge, including the current edge if ready.
3. **Ordered collection C[j].** Collecting j + 1 terms requires at least j + 1 transfers and at most one collection per clock. Use the maximum of T[j] and the previous collection plus one. This relaxation ignores which particular terms have arrived. That explains why a lower bound may be unattainable.

Each step uses only earlier lower bounds or observed history. The final collection edge plus three counts the collection clock, store and commit. The search below does not use this bound to prune schedules.

## Finding an attainable minimum

Search one absolute clock at a time. First service the earliest due request, breaking ties by age, then collect the head if buffered. If issue is legal, explore both granting and waiting. The slot follows the selected priority in either run. Merge states only at the same clock with identical issue count, ordered outstanding reads and their due or buffered status, per-slot reuse deadlines in next-sequence order and priority. Expired deadlines can be cleared. These quantities determine every future transition for this workload.

The immediate schedule supplies a feasible horizon. Eliminate states with more outstanding and unissued terms than remaining collection clocks. The first layer to finish gives an exact minimum under these choices. For ties keep the shortest deferral list, then the lexicographically earliest. The [independent test](../tests/test_launch.py) tries 195,840 four-read issue vectors across 64 fixtures, sorts the entire batch by due time, checks slot legality separately and compares the earliest feasible finish. It also requires the search to reject a horizon one edge too short.

The planner knows future delays and backpressure. It measures headroom for this deterministic model. An online controller would need a prediction strategy and would pay for wrong predictions. No RTL speed, area, energy or device measurements follow from these clock counts.
