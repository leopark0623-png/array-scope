# When two correct-looking logs share one wrong byte

[Explore five saved replays](../source.html) · [Checker](../verify/source_bytes.py) · [C++ fault study](../examples/source_study.py) · [ArrayScope](../README.md)

Download the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip), extract it and open `source.html` locally. Select **Two errors cancel**. The request issued at 7 first returns at clock 9. The sender holds the wrong value through backpressure. Both the raw port and the receiver log report 4 for A[0,0], although the input contains 3. The next read changes A[0,1] from 4 to 3.

| Term | Expected | Received | Difference |
| --- | ---: | ---: | ---: |
| k = 0 | 3 × 2 | 4 × 2 | +2 |
| k = 1 | 4 × 2 | 3 × 2 | −2 |
| C[0,0] | **14** | **14** | **0** |

The result publishes at clock 14. The copy discarded at 12 contains the first wrong value again. Four sample mismatches represent two damaged source reads. Only the two accepted original operands enter this dot product.

## Reproduce

Use Python 3.10+, a C++17 compiler, Make and optionally Node.js. Run from the project directory.

```sh
make build/watch
python3 -B examples/source_study.py --check --sweep
python3 -B -m unittest discover -s tests -p test_source_bytes.py
node tests/source.cjs
python3 -B -m verify.source_bytes examples/hold_pulse.json examples/ingress.csv examples/ingress.events
```

The last command checks a clean capture. To reproduce an error, run the following command separately. It intentionally exits with status 1. The checker recomputes the report from the stored stimulus, raw CSV rows and events. It ignores the saved diagnosis and injection list.

```sh
python3 -B -m verify.source_bytes examples/source_faults.json --case balance
```

Exit 0 indicates clean data, 1 identifies incorrect bytes with a replayable product, and 2 rejects malformed input, protocol or schedule disagreement, or a result inconsistent with the received data. The CLI accepts one complete shaped paired-replay trace. Clock, job, lane and matrix indices start at zero.

| [Saved case](../examples/source_faults.json) | First affected clock | Effect |
| --- | ---: | --- |
| balance | 9 | Two input errors cancel, as shown above |
| tail | 17 | A saved copy changes from 127 to −128 after publication at 14 |
| reset | 5 | A stalled read crosses resets at 6 and 7 and drops at 8 |
| reuse | 41 | A[0,3] changes in the second tile only. C[0,2] falls from 1031 to 1030 |
| split | 13 | A lane deferred by a bank conflict changes two outputs by +16128 and −16002 |

## Single-bit experiment

The study compiles a temporary version of the C++ memory model. It edits either the queued original at issue or a copy as it enters the replay bank. Each change precedes both observations. Receiver guards stay enabled. The normal build remains unchanged. A no-edit run of the temporary binary must match the baseline on both channels.

Six synthetic schedules exercise ID reuse, repeated resets, delayed copies, explicit operands, bank conflicts and a 3 × 5 × 3 multi-tile job with a one-byte link. Each of the 157 original lane bytes and 28 saved lane bytes is flipped once per bit in a separate execution, including the sign bit. A repeated presentation is part of the same trial. The five directed examples above are separate from these counts.

| Single-bit fault site | Runs | Changed final matrix |
| --- | ---: | ---: |
| Original in an interrupted job | 232 | 0 |
| Saved copy | 224 | 0 |
| Final job, multiplied only by zero in this tile | 16 | 0 |
| Other final-job operands | 1,008 | 1,008 |
| **Total** | **1,480** | **1,008** |

All 1,480 runs passed raw/event agreement and hold stability. The source checker located the first wrong clock, issue, lane and byte in every run. In 32 runs the first wrong sample occurred after publication. Those runs are already included in the table.

For a wider clean regression run `python3 -B examples/source_study.py --check --panel`. The checker found no data or arithmetic differences across 5,296 completed traces and 1,502,882 clocks. Another 284 schedules lacked a guarantee and are excluded.

## What the checker knows

1. [Port comparison](INGRESS.md) checks the scheduled controls, stability and decoded packets. A protocol failure stops data diagnosis.
2. The Python schedule supplies reference events. [Issue tracking](../verify/witness.py) maps these to jobs, tiles and matrix coordinates. The checker compares control events, classes, IDs and lane positions before reading each byte from the original stimulus. Observed IDs cannot redirect the lookup.
3. Every valid sample is checked, including copies and stalled offers. Only accepted originals from the final job populate the replay. The key includes the tile origin because two independent reads of one A element may disagree.
4. Direct integer dot products rebuild the received matrix. Each affected term reports both input pairs and the exact difference of products. The replay must match the C++ output even when the expected matrix differs.

This diagnostic adds location and arithmetic impact to the existing full schedule check, which already detects incorrect event bytes. It assumes the input and reference route are trusted. It cannot distinguish equal-valued substitutions or identify an electrical cause. The experiment uses deterministic software injection. It provides no hardware error-rate estimate.
