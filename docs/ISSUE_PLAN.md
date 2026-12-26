# What can you infer from a missing retry?

A trace reader shares memory with another client. The [port checker](PEER_AUDIT.md) can verify that every recorded request gets the right service. What if the reader never launched a request it owed? In AS2, a separate schedule predicts which requests should exist. An optional reset bit tests the schedule itself against the recorded reset input.

[Offline inspector](../peer-audit.html) · [Schedule model](../verify/issue_plan.py) · [JavaScript checker](../examples/peer_audit-check.js) · [Regression](../tests/test_issue_plan.py)

## Reproduce a missing request

Extract the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip). Open `peer-audit.html` and select **Missing retry**. The plan calls for a trace-reader reset at edge 6. The displayed C++ run has no such reset. Both runs are valid under their own configurations.

![The plan expects T0 to retry on tag 1 at edge 7, while the recorded port is idle.](../examples/issue_plan.svg)

1. At 5, both runs issue T0 on tag 0.
2. At 6, the planned reset cancels the logical request. Its physical tag stays busy until the old reply returns. A reset also suppresses issue on that edge.
3. At 7, the plan calls for a retry on tag 1. The recording is idle. The request queue and grant differ as a consequence. The inspector keeps all differences on this edge.
4. Choose **Extra retry** to reverse the two schedules. Choose **Retry matches plan** to follow a valid retry through the entire 104-edge run.

The final matrix is identical. The C++ builds use the same production code. The test deliberately pairs a recording with a different plan to model a configuration mistake. A port mismatch alone cannot identify a defective component.

From the project directory use Python 3.10+ and fresh filenames.

```sh
python3 examples/peer_audit.py --export missingRetry > missing.csv
python3 examples/peer_audit.py --check missing.csv --prefix first-eight.csv
python3 examples/peer_audit.py --check first-eight.csv
python3 examples/peer_audit.py --export plannedRetry > correct.csv
python3 examples/peer_audit.py --check correct.csv
```

Both checks of the missing retry return 1 at edge 7 with `issue` and `tag` pairs `[0,-1]` and `[1,-1]`. The correct run returns 0. The eight-edge prefix retains the entire plan. The [original exit codes and file limits](PEER_AUDIT.md) also apply to AS2.

## Measuring observability

![Among 96 possible reset positions, 8 alter requests immediately, 51 one edge later and 37 leave all ports unchanged.](../examples/reset_visibility.svg)

Fix the recording to the 96-edge no-reset run. Move one planned reader reset through all 96 positions. Each cell represents a separate experiment. In the reverse direction the regression also generates each reset run in C++ and compares it with the no-reset plan. The test classifies each case by comparing the two C++ issue streams directly before checking the software predictions.

| First difference | Positions | Explanation for this workload |
| --- | ---: | --- |
| On the reset edge | 8 | The reset suppresses an issue. |
| One edge later | 51 | A cancelled request or discarded response must be retried. |
| None in the request and port history | 37 | Edges 0–4, 27, 42, 57 and 67–95 leave the reader schedule unchanged. |

Try **Idle reset · ports only** at 27. The previous word was consumed at 26 and the next request is due at 28. The checker finds a match. Switch to **Idle reset · reset probe**. The same capture now includes the reset sample, expected 1 and recorded 0. The first 28 samples reproduce the disagreement.

Recording one extra logical bit per clock distinguishes all 96 planned reset positions in this experiment, up from 59. This costs 96 bits for the baseline if packed, or two additional ASCII characters per data row in CSV. The C++ model already exposes the bit. This comparison measures the information retained in a recording. It provides no physical area or timing estimate. A match still depends on an accurate probe and a trustworthy plan.

## How the references work

The [exporter](../verify/peer_audit.py) obtains installation dates from the [Python split-K model](../verify/split_k.py) using the original workload. It never reads installation or grant dates from the measured capture. For example, call `export(job, cfg, workload=(args, opts), record_reset=True)` with the intended configuration. Omitting the workload keeps AS1.

Python adds accumulated producer stalls to local installation dates. A record can enter the ring if the previous owner has been consumed. One optional staging word lets the producer advance past a blocked write. JavaScript instead advances a local program clock and tracks an explicit staging register. Both models reserve two logical response slots and allocate the lowest free physical tag. Only predicted replies feed back into the reader. Python records issue epochs, while JavaScript marks individual outstanding requests cancelled. The sink samples the registered head before incoming replies, so freed tags and new response data become usable on the next edge.

AS2 keeps the AS1 data columns, treating `issue` and `tag` as observations. Its first line for the missing retry is

```csv
AS2,full,96,rr,2,0,0,2,0000000000000001,oldest,3/1,1,10000,3,7,92,5/12/19/26/33/40/47/54,1,0,2,1,32,drop,6,ports
```

After the original 15 fields, append these ten values in order.

| Field | Values |
| --- | --- |
| Unstalled producer length | 1–8192 clocks |
| Local installation dates | Increasing slash-separated edges within that length, at least one |
| Ring size and staging capacity | 1–256 words, then 0 or 1 |
| Trace tags | 2–4 |
| Trace sink ready | Repeating mask with 1–32 bits and at least one open edge |
| Sink width | 8, 16 or 32 bits |
| Retention | `drop`, `head` or `all` for completed slots across a reader reset |
| Planned reader resets | `-` or up to 256 increasing wall edges from 0–8191, separated by slashes |
| Observation mode | `ports` for 18 comparisons or `reset` for 19. The latter requires a final `reset` column of zeros and ones. |

Run `make peer-audit-check` with Make, C++17, Python 3.10+ and Node 18+. It checks both formats, including the [visibility map](../examples/reset_visibility.py) and 162 combinations of staging, ring capacity, tags, sink width and retention with seeded reset schedules. Regenerate the map with `python3 examples/reset_visibility.py --write` after building the binaries.

AS2 currently models eager recovery and commit-based ring reuse. It accepts idle padding after drain. It checks the supplied plan, so a wrong plan shared with the producer can mask a mistake. A reset sample checks the input level only. Internal reset propagation, arithmetic and RTL behavior require separate checks.
