# Can one extra beat save three clocks?

[Open the offline explorer](../read.html) · [Run the experiment](../examples/read_delay.py) · [See the tests](../tests/test_read_delay.py) · [ArrayScope](../README.md)

A two-byte link delivers the inputs for a 2 × 8 by 8 × 1 signed integer product in **16 beats with sideband parity** and **17 with packed parity**. Both use the same one-entry FIFO. Read 0 issues at clock 8 with a source delay of 50 clocks. The next eight reads each have a delay of one clock. The product is always [−25840, −3852].

Only the receiver's repeating READY pattern changes below. The leftmost bit applies at clock 0. The controller keeps the same one-stall bound even when the receiver stays ready.

| READY | Sideband publication | Packed publication | Packed minus sideband |
| --- | ---: | ---: | ---: |
| Always 1 | 77 | 78 | +1 |
| 1011 | 82 | 79 | −3 |
| 1101 | 83 | 83 | 0 |
| 1110 | 77 | 84 | +7 |
| 0111 | 78 | 78 | 0 |

The four periodic patterns have the same 75% availability. Their phase determines which replies stall and when a replay competes with fresh data. A beat counts a link transfer. Publication also includes response handshakes, compute and stores.

## Follow clock 70

Extract the project ZIP and open `read.html`. Choose **1011**. The strip starts at clock 58 when the first source becomes available. Select a column or use the clock slider. Read indices start at zero.

| Clock | Sideband receiver | Packed receiver |
| ---: | --- | --- |
| 69 | Holds a copy of read 0 | Idle |
| 70 | Discards the copy of read 0 | Accepts read 5 |
| 71 | Accepts read 5 | Discards the copy of read 0 |
| 73 | Holds read 6 | Idle |
| 75 | Idle | Accepts the last read |
| 78 | Accepts the last read | Idle |

Both links finish the last beat of read 5 at clock 70. On the sideband path, the held copy owns the receiver until acceptance. The queue cannot release read 5 until clock 71. Later transfers land on two more stalls at 73 and 77. The packed path uses an extra beat on the first read and encounters a different sequence of receiver conflicts. Switch to **Always 1** to see the one-beat cost, then **1110** to see the opposite timing effect.

## Hold source delay constant

The [window experiment](PARITY.md) assigns delays by absolute issue clock. A 1 × 2 by 2 × 6 product then takes 86 versus 31 clocks when the second window starts at 20. Only the sideband request hits the window. With a matched delay of 59 on read 6, both paths wait for the same operands in the tile at row 0, column 4.

| Control | Sideband | Packed | Trace reproduced from the window run |
| --- | ---: | ---: | --- |
| Read 6 | 86 | 90 | Sideband at window start 20 |
| Read 5 | 86 | 91 | Packed at window start 18 |
| No slow read in this job | 28 | 31 | Neither path has a slow source |

The test compares every original event and raw port sample on the reproduced side, excluding only the new latency annotations. It also compares each pair's jobs, tile coordinates, waves, bank rounds, lanes, delays and output. The apparent 55-clock gain vanishes here. The READY example shows why matched source latency alone cannot guarantee a ranking.

## Reproduce

Use a C++17 compiler, Make, Python 3.10+ and Node.js for the control test. From the project root run

```sh
make build/watch
python3 -B examples/read_delay.py --check
python3 -B -m unittest discover -s tests -p test_read_delay.py
node tests/read.cjs
make read-delay
```

The last command runs the larger panel and can take several minutes. Omit `--check` from the Python experiment to refresh the embedded traces. The offline page uses precomputed C++ captures. It does not simulate arbitrary inputs in the browser.

To inspect one capture, save the stimulus and run

```sh
printf '%s\n' '2 50 1011 0 1 pool double 20 1 11 1 greedy 1 2 extra 9 mesh shift 0 fifo 1 2 shape 2 8 1 auto' > build/phase.txt
./build/watch --packed --slow-read 0 --ingress < build/phase.txt > build/phase.events 2> build/phase.csv
python3 -B -c 'import json,sys; print(json.dumps(dict(stimulus=sys.stdin.read())))' < build/phase.txt > build/phase.json
python3 -B -m verify.source_bytes --packed --slow-read 0 build/phase.json build/phase.csv build/phase.events
```

For sideband use `--sideband` on the probe and omit `--packed` on the checker. The raw CSV contains pins only. Keep the stimulus, flags and event stream together.

## What the index counts

The [probe](../tests/watch.cpp) accepts `--slow-read N` on shaped finite-link inputs. N is a decimal integer from 0 through 65535. The chosen read gets the stimulus delay of 2–64 clocks. All others take one clock. An absent index gives a uniform one-clock baseline. Both issue-time windows are disabled in this mode. Omitting the option retains the original calendar and output format.

The [C++ model](../src/stream.hpp) stamps the delay on each reserved packet. A `latency N D` event immediately precedes its issue. A bank spill counts as a new read. Blocked attempts, extra beats and replay copies do not advance N. Tile changes continue the sequence. A reset restarts it for the replacement job while outstanding packets keep their stored delay. Source availability is issue plus D. Queue ordering, serialization and receiver stalls can delay acceptance further.

The [Python reference](../verify/watch.py) derives N from prior tile lengths and progress within the current tile. The [source checker](../verify/source_bytes.py) verifies ingress bytes against the operand layout and recomputes the product. In a 3 × 5 by 5 × 3 test, the same A-bank spill issues at 8, 18 and 28. Resets at 9 and 19 cancel the first two. Their replies still arrive and drop at 16 and 26.

## How often did the order change?

The [matched panel](../examples/read_panel.py) reuses the [seeded shape and layout grid](../examples/origin_sweep.py). Resets at 0 and 1 precede all reads. Each completed pair processes the entire final job. Width, depth, arbitration, latency and layout stay fixed within a pair. Each row has 5,580 trials.

| Slow read | READY | Both complete | Packed slower | Tie | Packed faster | Sideband only | Packed only | Neither |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 1 | 3351 | 2814 | 537 | 0 | 3 | 18 | 2208 |
| 0 | 1011 | 3350 | 2756 | 592 | 2 | 14 | 19 | 2197 |
| 1 | 1 | 3705 | 3094 | 611 | 0 | 18 | 1 | 1856 |
| 1 | 1011 | 3695 | 3030 | 664 | 1 | 27 | 2 | 1856 |

The panel checked 4,038,214 sideband and 4,508,934 packed clocks in completed runs, including one-sided completions. Only 14,101 pairs supplied two publication times. The other 8,219 had at least one `unproven` replay schedule. Their event prefixes were checked through that verdict. No speed was assigned to them.

Two packed wins used FIFO service. The third used overlapping registered selection with oldest-ready arbitration. There were no packed wins under continuous readiness in this grid. These are synthetic, correlated trials with a single slow read per job and bounded replay. The rows have different eligible subsets. They give neither a general probability nor a proof of monotonicity. The model does not estimate a physical clock rate, parity gate delay or silicon area.
