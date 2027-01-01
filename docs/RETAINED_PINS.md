# What can a reader see during an update?

Open [Atomic publication](../retained.html) from the extracted [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip). At clock 39 the first word in the faulty reader changes from −11 to −4. Step to 40 and it recovers. Both readers report generation 0 throughout. A monitor checking only the generation and the final matrix would miss the transient.

## Contract and cost

The [example](../examples/retained_pins.py) sends three signed matrix jobs to the C++ pin model. Job 0 publishes a 2 × 2 result. Job 1 proposes a 2 × 3 replacement. If reset cancels job 1, job 2 computes a 1 × 3 fallback. The first result must remain intact until the next successful [commit handshake](OBSERVED.md). All clocks below start at zero. Samples follow the edge.

| Clock | Reset scheduled at 66 | Reset scheduled at 67 |
|---:|---|---|
| 26 | Publish job 0 | Publish job 0 |
| 39 | First three bytes of job 1 stored privately | Same |
| 59 | All 24 update bytes buffered | Same |
| 66 | Reset overrides acceptance and discards 24 bytes | Publish job 1 and finish before reset |
| 82 | Publish job 2 | Run already ended |

The two output banks reserve 16 + max(24, 12) = 40 bytes. The cache reserves two 6-byte slots and staging reserves 16 bytes. The total payload budget is **68 bytes**, with **49 bytes** live at peak in both runs. Keeping job 0 available costs an extra 16 bytes relative to reusing a single 24-byte result buffer. The update and fallback can share a bank because cancellation invalidates the entire pending result before reuse.

To isolate the timing cost, start a second model with an empty output bank at job 1. Rotate all three masks by the 27 elapsed clocks and move the reset by the same amount. Otherwise the control sees different bus opportunities. The update takes 56 clocks including cancellation and fallback, or 40 clocks without cancellation. The aligned control matches both durations and all external bus events for all 41 reset choices from 27 through 67. The model assumes a separate snapshot read path with no bus traffic. These byte and clock counts exclude trace storage, control bits, memory port implementation and physical timing.

## Reproduce the check

Run from the project root with Make, a C++17 compiler, Python 3 and Node.js.

```sh
make retained-pins-check
python3 -B examples/retained_pins.py
```

Use `--retain 1` with the replacement pin probe, or supply `update=(a,b)` to [capture](../examples/stream_pins.py). Input order is initial, update, fallback. Reset before or on the initial publication is invalid. The observer reads every signed word after every clock and emits a new `snapshots` entry only when the generation, shape or contents change. Each entry contains the first clock of the run, the visible generation and the full matrix. Generation −1 with an empty matrix means no publication. The trace rejects more than four million sampled words before compression.

The [independent reference](../tests/pin_reference.py) reconstructs products and expected publication edges from the input jobs and absolute calendars. It carries the expected array registers across the first handoff and clears them at reset. It derives cache occupancy from panel history and remaining demand transfers. The [suite](../tests/test_retained_pins.py) includes 160 seeded configurations, equal-valued results from different generations, invalid reset timing, the sample limit and corrupted accounting fields.

The [fault test](../tests/retained_fault.py) builds a temporary copy that selects three low bytes from the pending bank while exactly three update bytes are buffered. In this workload that state lasts one clock. Resets 27–39 prevent the faulty read. All 28 later cases diverge at clock 39 and recover at 40. Every other captured field agrees, including stores, final values and acceptance times. Run `python3 -B tests/retained_fault.py --write` to refresh the embedded traces. The default test checks them without writing.

This is a software experiment with one pending update and a single scheduled reset. The replay controls are tested in a mock DOM. RTL equivalence and hardware resource use remain unverified.
