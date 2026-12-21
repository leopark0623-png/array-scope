# Can the array with the lower worst-case time still tie?

[ArrayScope](../README.md) · [Interactive heatmap](../gaps.html) · [Sweep results](../examples/holes.csv) · [Tile trace](../examples/tie.csv)

At a 273 B input budget with two unavailable read slots per 64 clocks, the 8 × 8 mesh takes at most **2,019 clocks**. The 6 × 6 takes up to **2,022**. If you put both meshes on the same calendar, five placements still produce a tie. A lower maximum alone cannot guarantee a win on every input schedule.

Open the heatmap offline. Select **Rare tie**, then **Move one slot** and expand the tile tables. The two runs lose the same number of service opportunities per period. The cost depends on which transfers need them.

[Add write stalls](SHIFTS.md) to see how moving the output calendar affects later reads. For the read-only results below, keep the write slider at **Off**.

## What changes the decision?

All runs use the same [synthetic INT8 job](../examples/scale-24x16x24.txt) with 9,216 MACs. A slot is a zero-based value of the absolute clock modulo 64. Closing it blocks a read only when one is offered. The phase continues through computation and output writes. Each row below holds the number of closed slots fixed. Counts describe exhaustive placements, with no assumed probability distribution.

| Closed slots | Budget (B) | 6 × 6 max | 8 × 8 max | 8 × 8 wins | Ties | 6 × 6 wins |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 273 | 1,994 | 1,998 | 0 | 0 | 1 |
| 1 | 273 | 2,008 | 2,008 | 22 | 27 | 15 |
| 2 | 270 | 2,022 | 2,028 | 0 | 3 | 2,013 |
| 2 | 272–273 | 2,022 | 2,019 | 2,011 | 5 | 0 |
| 2 | 274 | 2,022 | 2,010 | 2,016 | 0 | 0 |

For exactly two closed slots the first budget with a smaller maximum for 8 × 8 is **272 B**. To win every paired comparison takes **274 B**, where the lead ranges from 8 to 18 clocks. The ties at 272–273 B occur at (2, 42), (2, 54), (3, 43), (3, 51) and (3, 59). The diagonal of the heatmap closes one slot only. Its cells are excluded from the two-slot totals.

## Account for the tie

Add demand waits, missing prefetch beats and drain clocks to each design's [always-ready time](SCALING.md). A missing beat moves one two-byte read to a later load. A pending read at the end of compute must finish before stores can start. Drain includes its acceptance edge. Adding all blocked attempts again would double count some delays and charge others that fit inside computation.

| Slots | Side | Clean | Demand waits | Missing beats | Drain | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2, 42 | 6 | 1,994 | 13 | 11 | 0 | 2,018 |
| 2, 42 | 8 | 1,998 | 20 | 0 | 0 | 2,018 |
| 2, 43 | 6 | 1,994 | 14 | 11 | 1 | 2,020 |
| 2, 43 | 8 | 1,998 | 18 | 0 | 0 | 2,016 |

At (2, 42), tile 0 on the smaller mesh starts computing at clock 99. Clock 106 hits slot 42. Only 25 reads complete in its 26-clock window, so tile 1 needs 23 demand beats instead of 22. On the larger mesh two early waits across the job still leave enough room for all 64 prefetches.

## Scope and independent checks

The two designs start cold, use a snake route and share the same port specification of two bytes per clock. Writes always succeed. There are no resets or compute holds. The 256–274 B budget covers two full input panels of 16 × P bytes each and staging. Three panels exceed the cap. Output registers, control logic and wiring are outside the budget. These are simulated clocks. No RTL timing, area, power or hardware performance is inferred.

- One new panel is needed at each tile transition. All transfers have two bytes, so an odd byte cannot fund another beat. At P = 6 the 26-clock compute window permits at most 26 offers including a held final offer. Staging beyond 52 B cannot help. At P = 8 the budget allows up to 18 B. We sweep 27 and 10 distinct stage sizes respectively. The 6 × 6 reference reserves 52 B, using 244 B in total.
- The [C++ driver](../tests/holes.cpp) runs the production stream for 37 configurations on 2,081 calendars. It checks each full product against a direct triple loop and checks read traffic (1,632 or 1,280 B) and writes (2,304 B).
- The [Python predictor](../examples/holes.py) jumps between tile events. It counts ready slots before the final compute edge, then allows one last offer subject to capacity. It checks elapsed clocks, blocked attempts, drain and prefetched bytes on all 76,997 runs, totaling 166,658,737 simulated clocks. [Trace tests](../tests/test_holes.py) also compare 55 CLI runs with an independent byte-level model.
- The browser walks clocks separately. The [viewer test](../tests/gaps.cjs) checks 111 grouped rows and optionally compares each placement with the C++ log.

## Reproduce from the project root

```sh
make all build/holes
python3 -B examples/holes.py --budget 273 --holes 2 42 > build/tie.csv
cmp build/tie.csv examples/tie.csv
python3 -B examples/holes.py --budget 273 --holes 2 43
python3 -B examples/holes.py --sweep > build/holes.csv
cmp build/holes.csv examples/holes.csv
PYTHONPATH=tests python3 -B -m unittest -v test_holes
build/holes < examples/scale-24x16x24.txt > build/holes.log
node tests/gaps.cjs build/holes.log
```

The full project check runs the sweep and the grouped browser test. The optional last two commands check individual heatmap positions, so an accidental permutation cannot hide behind matching totals.
