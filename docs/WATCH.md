# When do more memory tags hurt?

A tag lets the accelerator begin a replacement job while cancelled reads are still in flight. Each extra tag provides two more read slots. All tags share one return port. If a second reset cancels the replacement too, its outstanding traffic competes with the useful work.

![Two schedules compared by publication and drain time](../examples/watch.svg)

## Replay two counterexamples

From the project directory, use Make, a C++17 compiler and Python 3.10 or later.

```sh
make build/watch
printf '1 8 00001 6 15\n2 8 00001 6 15\n' | build/watch
printf '2 64 00001 5 6\n3 64 00001 5 6\n' | build/watch
python3 -B -m unittest discover -s tests -p test_watch.py -v
python3 -B examples/watch_study.py --check
```

Each input line specifies tag count, delay D, repeating READY word, first reset and second reset. Clock indices start at zero. The pattern 00001 opens the return port at clocks 4, 9, 14 and so on. Reads issued at 3 and 4 are both due at 3 + D. Other reads take one clock to become eligible. Reset suppresses service for one clock and replaces the job. A held reply must reappear with identical data even if it now belongs to a cancelled job.

**42 to 57 clocks.** With one tag, old requests block the middle job. Two tags let it issue reads at 9, 10 and 14. Its first transfer occupies clock 14. The reset at 15 leaves two more replies to discard at 29 and 34. Three extra handshakes cost 15 clocks. No arithmetic improvement can recover that time on a saturated return port in this example.

**97 to 32 clocks for the result, 75 to finish all traffic.** After consecutive resets, two tags force the final job to wait for tag zero. A third tag lets it issue at clock 9. It publishes after 32 clocks, but the cancelled replies still consume clocks 69 and 74. The saving is 65 clocks for a result consumer and 22 for a caller requiring a fully drained port.

## What the checker sees

The [C++ observer](../src/stream.hpp) receives the actual reply, READY and stale classification, then any collection and issue addresses, followed by a delimiter for every clock. It stays attached through asynchronous drain. It exposes neither the original issue clock nor an absolute generation on a reply. The [driver](../tests/watch.cpp) uses no stored simulator trace. It reruns every input with the observer detached and compares publication latency and the final signed result.

- `issue` and `collect` carry tag, slot and sequence. Sequence is zero here.
- `hold` and `take` describe a current reply. `old` and `drop` describe a stale reply waiting or accepted for discard. Each includes the address and lane/value pairs.
- `tick`, `reset` and `tail` close a clock. Count all three to get total elapsed clocks. `end` reports elapsed clocks to publication and the signed result. A reply at clock 74 ends at elapsed time 75.

The [independent Python model](../verify/watch.py) generates the expected transcript directly from the five inputs. For job g = 0, 1, 2 and term i = 0 through 3 the operands are −128 + 37i + g and 127 − 19i − g. Each fresh job spends two clocks loading. The checker tracks due times and breaks ties by issue time. A reset clears the in-order collection queue while leaving unreturned reads on the calendar. It rejects the first difference, including missing idle clocks, payload changes across reset, early capture termination or the wrong final dot product (−30,728).

The [two-bit listener](LIVE.md) still serves the fixed single-tag scheduler. Here slot numbers alone cannot identify a job. For example, run `3 2 10000000 6 12`. A held tag 0 slot 0 reply at clock 5 reappears as stale at 7. At clock 15, tag 0 slot 1 is still held while tag 2 slot 0 is allocated. Capturing tag, payload and the issue and collection events makes these checks possible. This experiment does not establish a minimum bus width.

## Measured in simulated clocks

The [study](../examples/watch_study.py) crosses D in {2, 3, 8, 16, 32, 64}, all 31 nonzero five-bit READY words, first reset at 3 through 7 and reset spacing 1 through 9. Each of 8,370 inputs runs with one to four tags. The checker compared 1,206,417 clock delimiters and their ordered events across 33,480 captures.

| Tags | Logical slots | Sum to publication | Sum through drain | Runs with a tail | Longest tail |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 2 | 312,547 | 312,547 | 0 | 0 |
| 2 | 4 | 317,826 | 317,826 | 0 | 0 |
| 3 | 6 | 225,071 | 288,022 | 2,591 | 53 |
| 4 | 8 | 225,071 | 288,022 | 2,591 | 53 |

Two tags slowed 1,059 inputs and tied the rest relative to one. Three tags improved 3,087, tied 4,224 and slowed 1,059. The aggregate reduction from one to three is **28.0% to publication** and **7.8% through drain**. A fourth tag cannot help three generations that already have distinct tags.

[Totals](../examples/watch_totals.csv) include runs with reset during a hold and runs with same-clock stale traffic and issue. [Paired comparisons](../examples/watch_comparison.csv) use positive savings for faster execution. Add the destination tag count before a witness to replay it.

These synthetic cases cover one PE, two active read credits, two replacements, fixed slot priority and no duplicate packets. See the [guarded study](POOL_GUARD.md) for single-copy captures. The driver uses a long latency table so only the initial slow pair is affected even under extended stalls. Slot counts are logical capacity. No area, clock frequency, synthesis or RTL results are inferred.
