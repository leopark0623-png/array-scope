# Two requests, one byte per clock

[Open the grant explorer](../arbitration.html) · [C++ model](../src/stream.hpp) · [Independent calendar](../tests/test_stream.py) · [Previous port experiment](PORTS.md)

The split retry can transfer an input and an output on the same clock. How much of its speed comes from letting a waiting read coexist with a write? Keep the two offers and give the path to C whenever a write can transfer. Otherwise A or B can transfer, even while C is held. A denied read keeps its original target, offset and data until acceptance.

## Results

| Retry design | Pending offers | Peak B/clock | Late clean / 880 | Late with one denial / 14,960 |
| --- | ---: | ---: | ---: | ---: |
| Shared | 1 | 1 | 294 | 6,370 |
| Write priority | 2 | 1 | 76 | 1,649 |
| Split | 2 | 2 | 67 | 1,496 |

Write priority recovered 4,721 deadlines relative to shared without losing a pass in the denial sweep. Across clean and disturbed cases, priority tied split in **15,654 of 15,840** runs and finished **five clocks later in 186**. A tie in elapsed time can hide different transfer times. The deadline is 479 elapsed clocks through commit.

We kept the [three synthetic jobs](../examples/blind.txt), 2 × 2 array, one-byte beats, row order, 187-byte payload reservation, paired lookup, tile caps and reset after five accepted update bytes. Only the retry changes. Two offers still need stable sources, separate control and arbitration. Actual port area, clock frequency, turnaround delays and bank conflicts are outside this model.

The [sweep](../examples/arbitration.py) covers every periodic binary read mask with half the slots open and a fundamental period of at most eight. Drop repetitions and keep the lexicographically first rotation. The 13 representatives have 88 distinct rotations. Cross these with two write phases of `01` and five commit phases of `00001`. Each start runs clean and with one grant removed in turn for each of 17 retry input bytes. Match generation, tile, panel, offset, width and payload. A collision with a successful write has no read grant to suppress. Each phase tuple gets the same weight, so longer masks contribute more trials. The counts describe this finite experiment.

## Three replays

1. **Burst recovery** selects `000111` at offsets (0,1,2) and denies tile 2 B[0]. Shared takes 488 clocks. Write priority and split both take 478. The denial moves from clock 334 on split to 335 on priority because a write owns clock 334.
2. **16 consecutive conflicts** selects `01` at (0,0,0) without a denial. Every odd read opportunity during the first conflict interval coincides with a write. Tile 2 B[0] holds 0x53 from clock 332 through 364. Select **Read accepted** to jump from the first conflict at 333 to acceptance at 365. The finite store ends at 363 and the following clock has no read slot. Priority takes 485 clocks against 480 for split. Opposite phases remove the collision. Across all starts, this mask accounts for 180 of the 186 gaps.
3. **Hidden 5-clock gap** selects `00011101` at (3,1,3), denying tile 5 B[0]. Shared takes 477 clocks, priority 472 and split 467. All three pass. Priority and split each miss 81 of 1,360 disturbed runs on this mask, yet six completions differ. Switch timelines to see which grants move.

## A sufficient condition for equal completion

Assume both retries start a tile's compute interval together with the same input prefixes. C service has the same absolute schedule in both designs. Count all open read slots from the first mesh clock through the last C transfer, excluding clocks that transfer C. If at least the next tile's cap plus one slots remain, even one lost grant leaves enough opportunities to fill the intended prefix. No read needs a drain. Subsequent demand reads then start at the same time with the same data. The fault follows the same logical byte, so this argument extends from the first tile through commit.

The four full tiles have four mesh clocks and 16 output bytes. The first short tile has two mesh clocks and eight output bytes. The final tile has no successor. The largest relevant caps are three and two bytes respectively. The [slot counter](../examples/arbitration.py) checks every read and write phase, including phases the workload may never reach.

| Read pattern | Minimum free slots, full / short | Need 4 / 3 | Different elapsed times |
| --- | --- | --- | ---: |
| 000111 | 6 / 3 | Met | 0 |
| 001011 | 6 / 2 | Inconclusive | 0 |
| 00011101 | 5 / 2 | Inconclusive | 6 |
| 01 | 2 / 1 | Inconclusive | 180 |

Seven masks meet both thresholds. Four more match empirically. Failing the sufficient test does not prove a slowdown. Write priority provides no general fairness guarantee for unbounded writes. Here a tile has finitely many stores and each mask has recurring service. After stores end, a held read can drain without competition.

## Reproduce

Run from the project root. The optional sweep rebuilds the raw records in `build/`. The final two commands compare the browser timeline with fresh C++ traces.

```sh
make check
python3 -B examples/arbitration.py
python3 -B examples/arb_view.py
python3 -B examples/arb_edges.py
node tests/arbitration.cjs --audit --edges
```

The [Python checker](../verify/retention.py) reserves output slots first, removes occupied slots from the read calendar and checks every C++ trace, including payloads, fill, counters, matrix and publication. The [browser](../arb.js) reconstructs the retry from reset time and action index. The audit compares elapsed clocks, denial and release times, simultaneous transfers and priority counters for 47,520 schedules. A further 2,664 replays cover all starts, rotating the selected loss and including the illustrated cases. The edge comparison checks 508,152 pre-commit clocks for tile, phase, input identity, output offset, contention and transfers. It groups MAC and stall into one mesh phase and omits payload values. Use `python3 -B examples/arb_view.py --write` to deliberately regenerate the compact fixture after rerunning the sweep.

To replay the first conflict directly with the selected row fixed across addresses, run the following command. The model rejects a request to deny clock 333 because arbitration already withheld that grant.

```sh
make all
table=2:3:0,2:3:0,2:3:1,2:3:0,2:3:1,2:3:0,2:3:0,2:3:1,2:3:0,2:3:1,2:3:0,2:3:1,2:3:1,2:3:0,2:3:0,2:3:0
./build/arrayscope --resume 1 --replace 1 --retain 1 --trace 1 --audit-output 1 \
  --size 2 --order row --cache 2 --stage 3 --capacity 188 --stalls 1 \
  --bandwidth 1 --read-ready 01 --write-ready 01 --commit-ready 00001 \
  --update-split 2:3 --switch-cost 2 --reset-after 5 --read-bits 3 \
  --retry-table "$table" --repeat-after 6 --prepare-pair 1 --retry-caps 2,3,2,3,1 \
  --retry-ports 2 --write-priority 1 < examples/blind.txt \
  | python3 -c 'import json,sys
v=json.load(sys.stdin)
print(v["stats"]["cycles"],v["trace"][333]["input"],v["trace"][365]["data"])'
```
