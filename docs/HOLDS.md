# The byte that changed for one clock

A response first presents **−15** and transfers **−15**. Its matrix product matches the reference. Did the sender keep its promise?

Download the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip), extract it and open [holds.html](../holds.html). Choose **Change only the middle sample**. Step between edges 41, 42 and 43. These are synthetic C++ captures. The table follows a comparison build so you can see what would have happened after a rejection.

| Edge | READY | Event | Clean lane 0 | Comparison lane 0 | Normal receiver |
|---:|---:|---|---:|---:|---|
| 41 | 0 | First offer | −15 | −15 | Keep packet |
| 42 | 0 | Still waiting | −15 | **−16** | Reject change |
| 43 | 1 | Transfer in comparison build | −15 | −15 | Already stopped |

The normal C++ receiver stops at 42 and produces **no matrix** for this input. In the temporary comparison build, only the held-original equality check is disabled. It accepts the original value at 43. Checking the first offer, the accepted packet and the output together misses the intervening change.

## Reproduce

Use Python 3.10+, Make and a C++17 compiler at the project root. Node.js is needed for the interaction test.

```sh
make build/watch
python3 -B examples/hold_study.py --check
python3 -B -m unittest discover -s tests -p test_hold.py -v
node tests/holds.cjs
python3 -B examples/hold_sweep.py
```

The [study](../examples/hold_study.py) compiles temporary guarded and comparison probes. Both inject faults before the receiver. It checks the guarded rejection message, clock, READY, byte and entire preceding trace against the comparison run. It also checks the clean probe against the [Python event model](../verify/watch.py). Neither production header is edited. Run the study without `--check` to rebuild the page and [pulse witness](../examples/hold_pulse.json).

To run the [standalone monitor](../verify/hold.py) on two saved traces, use these commands.

```sh
python3 -B -m verify.witness replay examples/hold_pulse.json > build/pulse.txt
python3 -B -m verify.hold build/pulse.txt || test "$?" -eq 1
python3 -B -m verify.witness replay examples/reply_flex_exposed.json > build/stable.txt
python3 -B -m verify.hold build/stable.txt
```

The first report gives start 41, edge 42, reason `payload`. The second passes stability even though the byte is stale. The monitor reads one completed four-lane watch capture. Exit codes are 0 for stable, 1 for a violation and 2 for an input or framing error. It needs no matrix inputs, issue IDs from the memory scheduler or predicted payloads. It checks the return packets and clock delimiters. Use the [full comparison](WITNESS.md) to validate the rest of the event stream.

## Why use two checks?

The [reduced example](REPLY_REDUCTION.md) reuses wire ID (1,1,0) after a cancelled read. Its old lane 0 carried −16. The current job expects −15. Select B[3,2] = 1 to expose the arithmetic effect, or 0 to mask it.

| Experiment | Offered bytes in the comparison build | Normal receiver | Comparison C[0,2] at B = 1 |
|---|---|---|---:|
| Clean with stalls | −15, −15 | Publishes | 1031 |
| Stale throughout | −16, −16 | Publishes | 1030 |
| Change at transfer | −15, −16 | Rejects at 42 | 1030 |
| Middle sample only | −15, −16, −15 | Rejects at 42 | 1031 |
| Change across reset | −16, reset, −15 on the cancelled read | Rejects at 19 | 1031 |
| READY always high | No stalled offer | Publishes | 1031 |

- **Stability** compares every subsequent active edge to the first stalled offer. The tag, slot, sequence, ordered lane positions and signed bytes must persist until transfer. A missing offer also fails. Reset suppresses service and converts a live read to a cancelled read. It preserves ownership and the pending data. A held duplicate remains a duplicate.
- **Correctness** requires independent knowledge of the source operand. The stale and late comparison runs have identical accepted packets and identical output. Only the late case violates stability. The stable error still needs the operand reference.

## Coverage and limits

For the middle sample, the study adds one low READY edge and permits two stalls. It tries every signed byte twice, once per multiplier. For each multiplier the guarded model and monitor reject all **255** changed bytes and pass the one unchanged byte. In the comparison model all **512** runs match the corresponding clean trace everywhere except the selected sample, including all accepted packets and output values. This exhausts one lane at one edge of a fixed schedule.

The [broader sweep](../examples/hold_sweep.py) reuses the seeded [shape and link cases](../examples/origin_sweep.py). Across 5,296 completed traces it checks 1,502,882 clock edges, 449,161 transfers and 122,071 reoffers, with 339 reset edges during holds. There were no stability violations. Another 284 schedules lacked a deadline guarantee and are excluded. The [tests](../tests/test_hold.py) cover changed IDs, lanes, dropped validity, repeated resets, copies after publication and malformed samples.

The monitor infers readiness on valid edges from event names. It cannot check a mislabeled READY signal or infer a missing transaction that never first appeared. The [raw port comparison](INGRESS.md) checks these gaps with a second record. The [viewer test](../tests/holds.cjs) checks controls and data using a DOM double. These software experiments establish neither RTL equivalence nor physical timing.
