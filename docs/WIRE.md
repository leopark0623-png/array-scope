# When can a stale reply pass a slot check?

[ArrayScope](../README.md) · [Interactive trials](../wire.html) · [All 28 substitutions](../examples/wire.csv) · [Input matrices](../examples/series.txt)

A small receiver can use a few address bits to route an out-of-order reply. Those bits have a limited lifetime. After a slot changes owners, the same address and lane mask can describe two different requests.

## Reproduce the experiment

Run from the project directory with a C++17 compiler, Make and Python 3. Open **wire.html** locally after extracting the ZIP. Select **Find equal result** to inspect the one substitution that changes the multiplier inputs while preserving every output byte.

```sh
make build/arrayscope build/wire-test
./build/wire-test
python3 -B -m unittest discover -s tests -p 'test_wire.py' -v
python3 -B -m unittest discover -s tests -p 'test_series.py' -v
python3 -B examples/wire_study.py --check
node tests/wire.cjs
```

Node is only needed for the viewer test. To print the unmodified wire capture, use the [three-job stimulus](SERIES.md) with two tags and the first pair of reads due at clock 11.

```sh
python3 -B - <<'PY'
from examples.series_study import INPUT, flags
import subprocess
subprocess.run(['build/arrayscope', *flags(2,9), '--wire','1'], input=INPUT, text=True, check=True)
PY
```

## Where identity ends

With `--wire 1`, the [C++ scheduler](../src/stream.hpp) keeps issue clocks for memory arbitration and diagnostics. It saves the sampled bytes on the memory side and clears the values in the local reservation. The [receiver](../src/wire.hpp) gets only a tag, a slot within that tag and an ordered list of signed bytes with lane positions. It looks up the reservation and fills it with the **received** values. The original reduction index and destination stay local. Default mode retains the full-identity implementation as a comparison.

- Each of 1–4 tags owns two slots. A request takes the lowest eligible slot by default. Guarded runs can [rotate priority](ROTATION.md). A valid reply must match a waiting or cancelled slot and exactly match its lane mask. Lane order is strictly increasing. Backpressure keeps the offer stable.
- Reset takes priority over transfer. It frees buffered replies and marks outstanding reads cancelled. A held offer must reappear unchanged after reset. Reissue for a tag waits for every cancelled slot of that tag to drain.
- On an ordinary edge, service the reply, collect the oldest eligible buffered packet, then issue. Collection and issue may reuse the same slot on one edge. A cancelled reply releases its slot on acceptance.
- With tracing enabled, each event in `wire` is `[clock, action, tag, slot, [[lane, byte], ...]]`. Actions are `issue`, `hold`, `hold-old`, `take`, `drop` and `collect`. Issue and collect carry empty lists. The separate wire log continues after commit until memory is quiet.

The [Python checker](../verify/wire.py) derives slot assignments from the full trace and reconstructs the post-commit transfers from deadlines and the ready mask. The [schedule tests](../tests/test_series.py) independently reconstruct grants, reset boundaries and return order. Across 252 combinations of delay and tag count, removing the wire log leaves the same JSON values as the full-identity run. On the example input, tag and slot require two address bits combined. The four slots hold up to eight operand bytes in total. This budget excludes control, lane masks and routing metadata.

## Replace one transfer

The [experiment](../examples/wire_study.py) compiles an isolated copy. It saves one reply, then substitutes it for a later transfer at the receiver boundary. Timing stays fixed. No extra bus cycle is inserted. Each trial starts clean. Eight transfers including two after commit give 28 ordered choices with the earlier transfer saved.

| Saved → replaced | Receiver | First visible evidence |
| --- | --- | --- |
| 14 → 15 | Rejects slot 0, which is free before issue | The intended packet uses slot 1 |
| 14 → 16 | Accepts tag 0, slot 0 after reuse | PE inputs differ at 16. The first store at 18 contains −16248 instead of −32512 |
| 16 → 17 | Accepts the same address again | PE inputs differ at 17. Both products equal −16256 and every store matches |

At 16 the healthy pair is (−128, 127). At 17 it is (127, −128). Repeating the first pair preserves their sum of products. The wire and processing element (PE) captures expose the difference even though the matrix and commit clock agree.

The receiver **rejected 18** substitutions to free slots. It **accepted 10**, of which nine changed the matrix and one preserved it. For a rejection during drain the simulation stops after the normal commit edge. The CSV leaves the matrix blank for every stopped run.

These are synthetic fault trials on one schedule. They give no estimate of a field failure rate. Normal operation assumes exactly one intact response per request. A finite address cannot distinguish an arbitrarily late duplicate once the same address and mask are live again. A longer reuse delay would cost issue opportunities and needs a bound on duplicate lifetime. RTL simulation, hardware timing, area and power remain unverified.
