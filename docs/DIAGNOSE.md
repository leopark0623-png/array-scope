# Which bit separates two identical traces?

[ArrayScope](../README.md) · [Offline inspector](../return-lane.html#diagnose) · [Download ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip)

Two different defects produce **the same complete 197-clock trace** when the probes are removed. Both return the correct matrix ten clocks early. Even observing the retained writer ID throughout this experiment leaves both explanations possible. One bit sampled just after reset separates them.

![Three clocks showing the read wait, saved writer and reload source for capture A](../examples/diagnose.svg)

Extract the ZIP, open `return-lane.html` and scroll to **Can the trace tell two faults apart?** Switch between A and B with **Saved writer** selected. Then select **One reset bit** and switch again. The display uses precomputed results. The command below analyzes new captures.

## Follow the evidence

A signed 1 × 5 row times a 5 × 5 matrix needs three passes of depths 2, 2 and 1. The [guarded policy](WIDE.md) normally lets a full pair displace a shorter tail, except while a blocking memory read is outstanding. The generator compiles two temporary variants of the C++ model. A omits the wait clear on reset. B disables the upgrade at clock 129 only. The control has neither change.

| Clock | Control | A | B |
|---:|---|---|---|
| 64 | Issue read | Same | Same |
| 65 | Reset clears wait | Wait stays set | Wait clears |
| 119 | Save tail W8 | Same | Same |
| 129 | W7 replaces W8 | Stale wait blocks upgrade | Upgrade disabled |
| 141 | K reads W7 locally | R requests memory | R requests memory |
| Total | 207 clocks | 197 clocks | 197 clocks |

All return `[4, -140, -36, 6, -138]`. The faulty captures agree on every non-probe field, including request and return events, arbitration and counters. Clock 141 is the first wrong source selection. A slot sample exposes a wrong decision 12 clocks earlier. The reset sample for A exposes a wrong state **76 clocks** before the source error. In B the bit is correct, ruling out the missed clear within the stated model.

## Reproduce

Use Python 3, a C++17 compiler, Make and Node.js from the project root. The first two commands need only Python and the checked-in captures.

```sh
python3 -B -m verify.diagnose examples/diagnose-reset.json --slots 10 --signals bus
python3 -B -m verify.diagnose examples/diagnose-drop.json --slots 10 --signals reset
make diagnose-check
make diagnose-sweep
```

[Control](../examples/diagnose-good.json) · [A](../examples/diagnose-reset.json) · [B](../examples/diagnose-drop.json) · [Generator](../examples/diagnose.py) · [Checker](../verify/diagnose.py)

For another single-workload run, use a traced `build/split-k --posted guarded` configuration with the usual slot count, delays and ready mask. Append **one** optional flag after all other options. Keep the slot count when analyzing the JSON.

- The default trace has no additional samples. Use `--signals bus` for requests, local uses and responses.
- `--observe-reset` emits `[clock, wait]` at each reset. Use `--signals reset`. This adds one logical state bit per reset, plus clock and serialization overhead.
- `--observe` emits `[clock, wait, saved_writer]` on reset and every live write completion. An empty slot is −1. Select `slot` for just writer IDs, `reset` for only the reset bits, or `both` for all readings. Samples follow consumption and retirement but precede same-edge allocation.

For example, produce a compact capture from the existing witness with the Python driver.

```sh
make build/split-k
PYTHONPATH=examples python3 -B - <<'PY' > capture.json
import json
from wide_mutation import witness, run
args, opts = witness()
print(json.dumps(run(*args, **opts, observe='reset')))
PY
python3 -B -m verify.diagnose capture.json --slots 10 --signals reset
```

## How the checker decides

The checker validates framing, output transfers, spill payloads, cancellation generations, occupancy and blocking read IDs. It reconstructs pending writers and committed values from transaction lifetimes. A response on the current clock still counts as pending when selecting the source. Each possible state tracks the saved writer and wait bit. At an active reset or an eligible upgrade, the healthy state can branch once into a fault hypothesis. The checker discards states that contradict the observations and merges identical states while retaining their candidate labels.

A separate healthy replay records the first mismatches as `[clock, expected, observed]`, with the writer ID appended for the source. It stops at a source change because later services can depend on the changed request. Candidate checking continues over the entire capture. A single healthy explanation gives `consistent`, a single fault gives `isolated`, multiple explanations give `ambiguous`, and no match gives `unexplained`. Invalid input raises an error. Ambiguity can include a healthy execution.

## Coverage and limits

- In the unmodified 127-clock workload without reset, 46 clocks await a read. The sweep injects a reset at each of the 127 positions in control and mutant builds. All 46 active cases change the trace. All 46 remain ambiguous with the bus or saved ID alone. The reset bit isolates the missed clear in all 46. The other 81 pairs match exactly.
- A second sweep compares 992 healthy runs against the Python timing reference over 220,404 clocks. It varies matrix dimensions, 1–13 slots, read and write stalls, logical and serial delays, and consecutive resets. With no probes, 816 runs admit only the healthy explanation and 176 also admit a masked fault. Every fully sampled run admits only the healthy explanation.
- The [regression tests](../tests/test_diagnose.py) include truncated records, invalid widths, wrong response data, missing probes, an unexplained bit, simultaneous issue and retirement, and a second reset that masks a missed clear.

These are synthetic C++ traces. The checker conditions on observed service times and a known slot count. The default mode considers at most one missed wait clear or one suppressed upgrade. A [separate workload plan](HANDOFF.md) enables job replacement and arithmetic checks. The optional `--persistent` hypothesis omits every reset clear. The checker does not infer arbitrary defects or validate panel timing. A unique match is relative to those hypotheses. No RTL equivalence, synthesis, physical timing or hardware measurement is implied.
