# When filling an idle slot delays recovery

[ArrayScope](../README.md) · [Local replay](../duplex.html#setup) · [C++ arbiter](../src/tagged_fetch.hpp) · [Python reference](../verify/setup_port.py)

A descriptor needs two eight-byte reads, A and B. The new model gives requests and replies **one shared transfer opportunity** per open setup clock. A work-conserving port serves either direction whenever it can. Does that guarantee earlier publication after reset?

![At clock 2 only round robin and reply-first accept A. Round robin also accepted A at clock 0.](../examples/setup.svg)

With delays of 8 and 1 clocks, the first reset arrives at 1 and the second at 3.

* **Round robin** sends A at 0 and again at 2. Both reads become obsolete. Each keeps its tag until its reply transfers. At clocks 4–7 neither tag is free and no reply is ready. Discarding stale replies at 8 and 10 lets the final job send A at 9 and B at 11. B returns at 12 and A at 17. Publication at 24 gives **24 − 3 = 21 recovery clocks**.
* **Request-first** misses the read at 2 because the slot belongs to replies. The unused tag lets the final job send A at 4. Publication at 20 gives **17 clocks**, despite three missed slots.
* **Reply-first** misses the read at 0 and sends A at 2. The final job sends A at 5 and publishes at 21, taking **18 clocks**.

The extra read happens before the last reset. Charging only post-reset transfers would hide its cause. This example has no contested opportunities. Select the third replay to inspect simultaneous demand.

## Reproduce

Use a C++17 compiler, Make, Python 3 and Node.js. From the project directory run

```sh
make setup-port-check
python3 -B examples/setup_port.py
python3 -B examples/setup_port.py --sweep
```

Extract the full project and open [duplex.html](../duplex.html#setup) locally. Choose a scenario and move the clock slider. The view plays recorded events offline. To regenerate the data and snapshot after a model change, run `python3 -B examples/setup_port.py --write` then `node tests/setup_port.cjs --write`. The check target compares both files with fresh output.

## Policy contract

Append `--setup-port rr 101` to a tagged command ending in `--reshape drain READY --descriptor --tags 2 DA DB`, optionally after `--feedback H`. See [the complete fixture](../examples/setup_port.py). The option accepts one or two tags, delays from 1 to 64 and a repeating binary mask of 1–32 bits containing at least one 1. Feedback requires two tags. Overlap, defer and forecast are incompatible with this mode.

On a tagged setup edge (G), mask bit `clock % length` replaces the independent read and return grants. Other traffic keeps its existing calendars. Omit the option to retain the [independent grants](DUPLEX.md), including simultaneous transfers.

| Policy | First preference | State change |
| --- | --- | --- |
| rr | Request | Serve the sole eligible direction or break a tie by preference. After a transfer prefer the other direction. |
| fixed-r | Request | Alternate on every open G, including idle or missed slots. |
| fixed-p | Reply | Same alternation, starting with replies. |

A reset (X) cancels an unaccepted offer. Accepted reads keep their tags. The next owner discards old replies. Arbitration state survives X. A masked edge or any non-G clock leaves the preference unchanged. A freed tag becomes available on the next clock.

The JSON field `setup_port` counts every G across all generations exactly once as closed, idle (open without demand), missed (open with demand in the unserved direction), requests or replies. Contests count open edges with both directions eligible and overlap the transfer counts. Recovery counts clocks strictly after the final X through publication (V).

## Synthetic comparison

Each mask covers 1,280 combinations of A and B delays 1–8, first reset 1–4 and reset spacing 1–5. All policies start from the [same matrix job](../examples/fetch.py) with two tags and eager issue. Both replacements compute −128 × 127 = −16,256. Each row compares round robin with the **faster of the two fixed phases for each input**, an optimistic baseline chosen after simulation.

| Mask | RR faster | Equal | RR slower | RR slower than both | Peak clocks RR / fixed-r / fixed-p |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 643 | 355 | 282 | 45 | 23 / 24 / 24 |
| 01 | 552 | 512 | 216 | 8 | 26 / 28 / 28 |
| 101 | 457 | 541 | 282 | 18 | 24 / 27 / 27 |
| 1001 | 451 | 658 | 171 | 0 | 26 / 29 / 29 |
| All | 2,103 | 2,066 | 951 | 71 | 26 / 29 / 29 |

For example, with mask 01, delays 3 and 1 and resets at 1 and 2, round robin uses clock 5 for B while request-first leaves it unused. Recovery takes **14 / 18 / 20** clocks. The lower peak for round robin across this grid coexists with 71 cases where both fixed phases win.

## Verification and limits

The C++ model scans physical slots. The Python reference orders due replies in a heap and chooses the least recently served direction on a tie. A separate [trace audit](../verify/descriptor.py) checks grants. The [regression](../tests/test_setup_port.py) also replays 27 short selections as external grants and compares the original result fields.

If both directions are ready, the loser gets the next open G provided demand persists without reset. With at most Gmax clocks between opportunities, a continuously eligible direction therefore waits at most two opportunities (at most 2 × Gmax clocks during uninterrupted setup). This is a direction guarantee. It excludes time waiting for a tag, reply latency and repeated cancellations. For the aggregate [recovery bound](../verify/restart_bound.py), round robin can charge one gap to each transfer because some transfer always wins when demand exists. A fixed policy may need two gaps.

These are cycle counts for synthetic inputs. Spill traffic drains before shared setup. The model does not include simultaneous spill arbitration, direction turnaround delays, RTL timing, resource use or device measurements.
