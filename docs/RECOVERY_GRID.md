# A deadline can fail after the matrix finishes

A trace reader shares an accelerator's clock but can keep working after
the final matrix is ready. How long should a test keep injecting resets?
A test that stops injecting them at edge 91 misses **all ten** failures
of a 147-clock deadline with three read IDs and head retention.

[Explore the map](../trace-reader.html#recoveryGrid) after extracting the
[project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip).
Click a cell or adjust both reset edges. **First miss** chooses the earliest
second reset that breaks the selected deadline, then the earliest first reset.

![Ten late pairs lie to the right of the original cutoff at edge 92](../examples/recovery_grid.svg)

## Where to stop testing

The [eight synthetic jobs](../examples/coupled.py) install on enabled edges
5, 12, 19, 26, 33, 40, 47 and 54. Six 32-bit ring words hold their records.
Two response credits limit live reads. Masks `101` and `0011` repeat from
edge zero for requests and returns. A grant starts a 12-clock first read
or a 32-clock retry. The sink accepts one word at edges 1, 6, 11 and so on.
Joint finish counts clocks through matrix publication, final delivery and
the return of all cancelled requests.

1. Without a reader reset all nine designs finish in 92 clocks. The first
   reset must fall on edges 0–91 to have any effect.
2. Try every first reset. The latest finish is 127 clocks. A second reset
   could therefore matter through edge 126. A completed job never restarts.
3. Compare the original 4,186 ordered pairs with first edge less than second
   through edge 91, then add 92 × 35 later pairs. All designs use the same
   7,406 inputs. A reset after a design finishes leaves its time unchanged.

The [driver](../examples/recovery_grid.py) checks the first two bounds before
accepting results. This covers up to two reader resets for these inputs.
Counts describe schedules, with no assumed probability distribution.

## Which resources help?

Flush invalidates all buffered responses. Head protects the next word if
already registered. Both protects every completed slot, including a younger
reply behind a missing head. All three cancel outstanding requests on reset.
Physical IDs remain occupied until stale replies return. Extra IDs let retries
start earlier without increasing the two live credits.

| IDs | Policy | Worst single | Worst pair through 91 | Worst pair through 126 | Misses through 91 | Misses through 126 |
|---:|---|---:|---:|---:|---:|---:|
| 2 | Flush | 127 | 162 | 172 | 614 | 1,314 |
| 2 | Head | 117 | 152 | 152 | 188 | 348 |
| 2 | Both | 117 | 152 | 152 | 188 | 347 |
| 3 | Flush | 127 | 162 | 172 | 70 | 367 |
| 3 | Head | 117 | 147 | 152 | 0 | 10 |
| 3 | Both | 117 | 147 | 152 | 0 | 9 |
| 4 | Flush | 127 | 162 | 172 | 70 | 367 |
| 4 | Head | 117 | 147 | 152 | 0 | 10 |
| 4 | Both | 117 | 147 | 152 | 0 | 9 |

Times are model clocks. A miss means strictly more than 147 clocks.
For a **152-clock** deadline, two IDs with Head suffice. Every tested
design misses **147** at least once. A third ID with Head cuts the miss
count from 348 to 10 while leaving the worst finish unchanged. A fourth
ID adds tracking state with no gain on these two metrics. Retention needs
control that can keep valid data across a reader reset. It assumes a sink
that still owns that data. The comparison keeps payload capacity fixed
and does not estimate gate area, frequency or power.

## Three diagnostic pairs

- **51 and 111, already buffered.** With three IDs and Head, the matrix
  finishes in 92 clocks. Records 6 and 7 return at 106 and 110. At 111
  both slots are full and all IDs are free. Head delivers 6 on that edge
  but discards 7. The retry issues at 112, takes the grant at 113, returns
  at 146 and reaches the sink at 151. That makes 152 clocks. Both also
  retains record 4 at the first reset, so it finishes in 92 clocks before
  the second reset can act.
- **57 and 72, IDs occupied.** With two IDs and Head, each reset sees two
  pending reads and zero stored replies. After the second reset record 5
  waits until 99 to retry. A third ID allows it to issue at 73. Joint
  completion improves from 152 to 137.
- **63 and 98, reply on the reset edge.** Even with three IDs and Both,
  record 5 returns on the second reset edge. The reader cancels it before
  it can become a registered response. The next retry issues at 99 and
  joint finish is 152. Retaining registered data cannot save this reply.

## Reproduction and checks

Use Make, a C++17 compiler, Python 3.10+ and Node.js 18+ at the project root.

```sh
make recovery-grid-check
python3 -B examples/recovery_grid.py --pair 51 111
python3 -B examples/recovery_grid.py --pair 57 72
python3 -B examples/recovery_grid.py --pair 63 98
```

The [batch harness](../tests/recovery_grid.cpp) drives the production
[C++ reader](../src/trace_port.hpp) one edge at a time, using the installation
stream checked against the matrix baseline. It verifies delivered payloads
and order. A separate [Python predictor](../verify/reset_depth.py) jumps
between events and reconstructs the missing sequence from live requests and
stored replies. The driver compares writes, issues and IDs, grants, replies
and cancellation flags, deliveries and both finish times for all **67,491**
reader runs. The [full coupled model](../src/split_k.cpp) separately replays
**891** cases including every single reset and worst-pair witnesses. These
check the signed matrix, stalled producer and sink stream. The offline map
stores only the checked finish times. These are software simulations.
