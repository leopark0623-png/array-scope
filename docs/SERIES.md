# Can the answer be right while a tag is reused too early?

[ArrayScope](../README.md) · [Offline replay](../series.html) · [Three inputs](../examples/series.txt) · [252 runs](../examples/series.csv)

Reset cancels an operation in the array. It cannot withdraw a memory read that has already sampled its operands. When a small tag counter wraps, a late packet can share a tag with a new job. A test that checks only the final matrix can miss the collision.

## Find the first illegal edge

Open **series.html** from the extracted project ZIP. Select **D = 9** and **2 tags**. This synthetic case computes three different 1 × 2 by 2 × 2 products on one processing element with two output tiles. Resets at 4 and 9 interrupt the first two jobs. Packet IDs are absolute issue clocks, starting at zero.

| Clock | Event | Consequence |
| ---: | --- | --- |
| 2, 3 | Job 0 issues two reads with tag 0 | Both become eligible at 11 |
| 4 | Reset | Both reads remain in memory |
| 7, 8 | Job 1 issues two reads with tag 1 | Both become eligible at 71 |
| 9 | Reset | Job 2 needs tag 0 again |
| 11–13 | The return port holds packet 2 | Panel loading ends at 11. Issue stalls at 12 and 13 |
| 14 | The port discards packet 2 | Packet 3 still owns tag 0. Issue must wait |
| 15 | The port discards packet 3 | Job 2 can issue on the same edge |
| 24 | Job 2 publishes **[−32512, −510]** | Two tag 1 reads are still outstanding |
| 71, 72 | The port discards packets 7 and 8 | All slots are free 48 clocks after commit |

The [fault experiment](../tests/series_fault.py) compiles an isolated copy of the C++ model with a guard that waits only while **two** obsolete packets share the incoming tag. The first extra issue occurs at 14. The physical tag already belongs to packet 3. The model tracks old packets separately, so even the faulty build produces the correct final matrix. The [ownership audit](../verify/dual.py) rejects the illegal reuse. This is a protocol counterexample. It does not demonstrate numerical corruption in hardware.

## Compare visibility and quiescence

Each tag reserves two bank packets. Each packet here can hold one signed byte from A and one from B. The following values are **zero-based edge numbers**. Total clocks through commit equal the commit edge plus one.

| Tags | Payload | Commit at D = 32 | Quiet at D = 32 | Runs with a post-commit tail |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 4 B | 44 | 44 | 0 / 63 |
| 2 | 8 B | 44 | 72 | 52 / 63 |
| 3 | 12 B | 22 | 72 | 63 / 63 |
| 4 | 16 B | 22 | 72 | 63 / 63 |

At D = 32, one tag prevents job 1 from issuing before the second reset. Two tags let it issue reads that will later need disposal. Both configurations publish at 44. A third tag lets job 2 start without waiting for job 0, cutting time to publication from 45 to 23 clocks. The extra tag leaves the last discard at 72. A consumer can use the result earlier. A controller requiring a fully idle interface must still wait.

The [generator](../examples/series_study.py) sweeps D from 2 to 64. Delay depends on the issue clock modulo 64. Phases 2 and 3 take D and D − 1 clocks, phases 7 and 8 take 64 and 63, and other phases take one. The return mask repeats 1111111111100011. A delayed retry can hit the same slow phases in a later period. All other external interfaces are ready. The chart uses every run. The lower replay has recorded edges for D = 9, 32 and 64.

## Reproduce

Use C++17, Python 3 and Node.js from the project root.

```sh
make
python3 -B examples/series_study.py --check
python3 -B examples/series_study.py --capture 2 9 > build/series.json
python3 -B verify/stores.py examples/series.txt build/series.json
python3 -B tests/series_fault.py
python3 -B -m unittest discover -s tests -p test_series.py -v
node tests/series.cjs
```

For a smaller command with uniform delay, try the same three jobs with all interfaces ready.

```sh
build/arrayscope --resume 1 --replace 1 --order snake --size 1 --banks 4 \
  --bandwidth 4 --copy-width 1 --stage 0 --response elastic --return-path tagged \
  --credits 2 --latency 16 --reset-list 4,9 --tags 2 < examples/series.txt
```

## Interface and verification

* Pair `--reset-list` with `--tags 1..4`, replacement and [two tagged credits](CREDITS.md). Supply 1–32 strictly increasing absolute reset clocks and one additional same-shape matrix pair per reset. A reset on a commit edge wins. An unused reset after an earlier successful commit is an input error. The original `--reset-at` mode is unchanged.
* Generation numbers identify transactions in the output sink. Only memory tags wrap, using generation modulo tag count. A new generation may load panels while blocked. It cannot issue a bank read until every obsolete packet with its tag has been discarded. The shared port services one packet per clock, ordered by eligibility and then issue time. Reset suppresses service even for a held packet.
* `reset_at` records the first cut. `return_path.resets` lists all cuts. Each entry of `cancellations` gives the oldest cancelled issue and pending prefix and suffix sizes. `aborted` lists memory-owned issues across resets. `flushed` lists already buffered replies that need no further service. `tag_wait` counts otherwise eligible issue clocks lost to a tag conflict.
* The transaction, main trace and statistics stop at commit. `outstanding` lists obsolete issues at that edge. Only the memory model continues. `tail_drops` records accepted [issue, discard] pairs after commit. `quiet_cycle` is the last such discard or the commit edge if no work remains.
* [Regression tests](../tests/test_series.py) splice separately scheduled jobs, check every edge, reconstruct physical bank use and compare PE partial sums and output bytes. They exercise consecutive resets, a held offer across wrap, partial stores, all eight slots occupied and 96 seeded cases. [Replay tests](../tests/series.cjs) compare 12 timelines against fresh C++ captures.

This experiment models bounded tags with exact internal packet identities and one synchronous reset domain for the array. It assumes eventual return service and no new submissions after publication. Resource counts cover packet payload only. No RTL equivalence, synthesis or device measurements are claimed.
