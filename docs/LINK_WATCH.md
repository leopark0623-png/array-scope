# When an old reply arrives after reset

[ArrayScope](../README.md) · [Interactive comparison](../link-watch.html) · [Local bank baseline](BANK_WATCH.md)

A reset clears the tile and its accumulators. A read that has left the controller may still return. How much time does it save to start reading again before the obsolete packet has been discarded?

## Reproduce

Use Make, a C++17 compiler, Python 3.10+ and Node.js 18+ from the extracted project.

```sh
make link-watch-check
printf '1 2 1 1 1 2 3\n' | build/flight --resume 1 --trace 1 --order snake \
  --size 2 --banks 2 --bandwidth 2 --copy-width 2 --response elastic \
  --response-ready 10 --return-path tagged --latency 1,1,5 --reset-at 3 \
  --sum-guard 13 --check-advance 5
```

Expect a result of `[[5]]`, 15 matched clocks, a null first mismatch and an obsolete packet discarded at clock 8. Change `tagged` to `drain` to get 23 clocks. Try both again with `--latency 1,1,7`. Open `link-watch.html` locally to switch between these runs and inspect the response source at each clock.

## Two clocks can reverse the choice

The synthetic job computes [1, 1] times [2, 3]ᵀ on a size-two array. A read issued at clock t takes the latency at index t modulo 3. The response port accepts on even clocks for mask 10. The original request leaves at clock 2. Reset at 3 cancels its destination. The restarted job finishes loading operands at clock 5.

| Latency sequence | Drain | Tagged | Tagged advantage |
|---|---:|---:|---:|
| 1, 1, 5 | 23 | 15 | 8 clocks |
| 1, 1, 7 | 17 | 19 | −2 clocks |

- **1, 1, 5.** Tagged issues at 6. Both replies are due at 7. The older packet wins, waits through backpressure and is discarded at 8. The first live response transfers at 10 and the second at 12. Drain starts at 8, hits two long latency slots at 8 and 14 and accepts the last response at 20.
- **1, 1, 7.** Tagged accepts its first live response at 8, before the old reply arrives. Its second request now lands in a seven-clock slot and must wait until 16 for acceptance. Drain discards the old reply at 10 and issues at 10 and 12. Both slots take one clock, with acceptance at 12 and 14.

Two output transfers finish each job. The model reserves four payload bytes for Drain and eight for Tagged, covering two lanes on each operand side per packet. Tagged can hold one live and one obsolete packet. These are payload capacities only. They exclude tags, control logic and routing.

## Sweep and failure replay

[The experiment](../examples/link_watch.py) varies the three latency entries independently over 1–7, 1–4 and 5–11 clocks. Six masks give 1,176 paired runs. Each configuration uses the same reset and operands.

| Ready mask | Tagged faster | Equal | Drain faster | Simultaneous arrivals |
|---|---:|---:|---:|---:|
| 10 | 146 | 38 | 12 | 34 |
| 1 | 159 | 14 | 23 | 39 |
| 01 | 142 | 32 | 22 | 40 |
| 101 | 180 | 12 | 4 | 32 |
| 001 | 180 | 16 | 0 | 28 |
| 100 | 160 | 36 | 0 | 40 |
| Total | 967 | 148 | 61 | 213 |

A temporary build gives the newer reply priority on an arrival tie. It matches all 963 non-tie tagged controls. At each of the 213 ties the monitor flags the first incorrect owner, including 98 blocked first offers and 21 cases with no change in total clocks. All final products remain 5. This is an arbitration error under the stated contract, with no observed numerical corruption.

The first live read ties 168 times. The remaining **45** involve the second read. Select **Second collision** in the replay. With 3, 1, 9 and mask 10, request 6 overtakes the old packet and retires at 10. Request 10 then ties request 2 at 11. A test that stops at the first successful post-reset multiply misses this case.

## Independent checks and limits

The [C++ monitor](../src/advance_watch.hpp) retains the cancelled issue clock and lane mask across restart. It predicts eligibility from the absolute issue clock, orders responses by arrival time then age, and compares ownership before checking the refill. A blocked response holds its source. An obsolete packet can also arrive during operand loads or output writes.

The [Python reference](../verify/bank_watch.py) reserves a discard slot and schedules live rounds against it. An earlier live packet can displace that reservation. It checks exact payloads, response sources, bus transfers, mesh signatures and outstanding state through completion. The [port audit](../verify/return_path.py) independently orders observed requests and rejects reversed priority at the same clock. [Tests](../tests/test_link_watch.py) include serial and elastic returns, clipped tiles, reset on each edge, malformed records and an old packet still outstanding at completion.

Mode 5 covers unstaged, single-credit snake traversal with one optional reset and a retry of the same operands. It excludes replacement jobs, multiple resets, split transfers and recycling. Mode 4 remains the local cancellation control. These cycle counts describe periodic synthetic service. No hardware timing, synthesis or RTL simulation is implied.
