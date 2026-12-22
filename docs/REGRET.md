# Which decision added time?

[Decision explorer](../regret.html) · [984 workloads](../examples/regret.csv) · [Search](../verify/regret.py) · [Back to ArrayScope](../README.md)

The same observed reply history can favor [opposite decisions](RANGE.md). Once a controller has made a choice, how much of the remaining delay could a perfect scheduler still recover?

## Replay case 445

Extract the project ZIP, open `regret.html` locally and select **Next loss**. Each bar represents one opportunity to issue. To obtain the two complete C++ traces at the third loss, run these commands from the project directory with a C++17 compiler and Python 3.

```sh
make build/arrayscope
python3 -B examples/regret_study.py --witness 445 range 30 > pair.json
python3 -c "import json; p=json.load(open('pair.json')); print([p[k]['stats']['cycles'] for k in ('before','after')])"
```

Expect `[89, 91]`. The memory latency pattern reverses at clock 20 in each 64-clock period. At 23 both samples still describe reads launched before the reversal. The job takes 109 clocks, while an offline schedule takes 85.

| Decision clock | Range action | Best finish before | Best finish after | Added clocks |
|---|---|---:|---:|---:|
| 23 | Wait | 85 | 87 | 2 |
| 25 | Wait | 87 | 89 | 2 |
| 30 | Issue | 89 | 91 | 2 |
| 36, 42, 48, 54, 60, 84, 90, 96, 102 | Issue at each | 91 | 109 | 18 |

Every omitted decision costs zero under this accounting. By clock 30 the most recent odd launch used for prediction is still clock 17. The controller keeps issuing on even clocks. At the last decision the odd sample is **85 clocks old**. Discarding it after age eight still leads to immediate issue. A probe on every fourth proposed wait also misses this sequence because the controller stops proposing waits.

## What the two schedules establish

Freeze all choices before the selected edge. Minimize completion with the current action free, then minimize it again with the observed action fixed. Both searches can choose all subsequent eligible waits, even when the controller itself would force a grant. The difference is nonnegative because fixing an action removes options. Each new minimum becomes the next decision's starting value. The differences therefore sum to the observed time minus the offline minimum.

The [two-slot model](LAUNCH.md) fixes ready signals, deadlines, rotation, sequence width, reset history and in-order collection. A memoized search visits pairs of clock and physical state, breaking equal finishes by wait count and then wait clocks. The observed final collection bounds every prefix because the actual suffix is feasible. A branch needs at least one clock per remaining collection. The search accepts at most 256 clocks beyond the start of the final job. These signed dot products finish at the final zero-based collection index plus three, including the store and publication.

The offline scheduler knows future delays. The controller sees only wire evidence. A positive cost describes a lost opportunity under that prefix. Editing one controller rule can change later observations and need not recover that many clocks.

## Does forgetting help?

All three policies receive the same kind of information. Their launch decisions determine which samples arrive. Range retains the last accepted interval per launch parity. Expire ignores a comparison if either launch was more than eight clocks ago. Probe issues on every fourth proposed wait using retained intervals. See the [age contract](MODEL.md) and [interval rule](RANGE.md).

| Synthetic set | Offline clocks | Range | Expire | Probe | Expire faster / tied / slower than Range | Probe faster / tied / slower than Range |
|---|---:|---:|---:|---:|---:|---:|
| Existing 936 | 37,259 | 40,144 | 40,832 | 40,643 | 66 / 589 / 281 | 19 / 723 / 194 |
| Separate 48 | 4,074 | 4,462 | 4,608 | 4,602 | 11 / 9 / 28 | 12 / 4 / 32 |

The [additional grid](../examples/age_cases.py) crosses two initial phase orders (one and five clocks), three ready masks, both slot policies and four patterns (stable or reversing at 27, 39 or 51 in a repeating 64-clock table). Each has 32 terms, a three-clock guard and one sequence bit.

On the existing set, 1,278 of 11,859 Range decisions increase the minimum. Regular issues account for 2,026 clocks, forced grants for 436 and waits for 423. Of these 2,885 clocks, 1,697 coincide with a sample older than eight when both samples exist. Age alone is a poor trigger. Expiration improves case 470 from 104 to 94 clocks but slows case 492 from 107 to 147. Probing helps case 496 (120 to 111) and hurts case 456 (84 to 100). Immediate issue remains the default.

The C++ predictor stores two additional launch timestamps. With 32-bit timestamps that is 64 bits of state beyond interval tracking, assuming an existing clock counter. This estimate excludes comparison logic and parameter storage. All timings are simulated. No synthesized area, frequency, power or hardware speedup is inferred.

## Verification and file format

```sh
make test
python3 -B examples/regret_study.py --check
node tests/regret.cjs
```

The [independent short test](../tests/test_regret.py) chooses four launch clocks from eleven, sorts replies by due time, reconstructs transfers and checks slot availability. Across 32 configurations it compares both minima and both wait lists against 2,889 feasible calendars finishing within the test window. The [study](../examples/regret_study.py) replays each policy's full wait list without prediction. For every positive cost it checks both optimal continuations in C++, including prior wire history, completion time and signed output. Use `--witness ID MODE CLOCK` on a positive cost with mode `range`, `expire` or `probe`.

CSV columns after `offline` repeat for each policy. The four action columns give added clocks. Their sum plus `offline` equals `cycles`. The `losses` count includes only positive costs. The `first` clock is −1 when none occur. The `old` count includes eligible decisions where both histories exist and at least one age exceeds eight, even when the policy ignores the sample.
