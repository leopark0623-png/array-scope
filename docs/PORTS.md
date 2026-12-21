# Can a write pass a stalled read?

[Interactive comparison](../ports.html) · [Synthetic jobs](../examples/blind.txt) · [C++ model](../src/stream.hpp) · [Reference calendar](../tests/test_stream.py)

A one-byte prefetch can delay the entire output of a tile if the next read slot comes late. The [paired lookup](LOOKUP.md) tries to avoid this by choosing how much to prefetch. This experiment asks how far those controls can go, then gives writes an independent channel during retry.

## Matched experiment

The signed 2 × 2 mesh runs three jobs in row order. The first publishes a result. The second resets one clock after its fifth accepted output byte. The cold retry takes over the provisional bank. All three designs keep the visible result intact until the final commit. Each uses two cache slots and three staging bytes. The model reserves 187 payload bytes under a 188-byte limit.

The controller samples accepted reads at clocks 0–2 and 6–8. It ORs the two words and selects one of two prepared rows by reset parity. Keep the table and the six-clock observation gap fixed, even on the new eight-clock pattern. There the second observation can sample a different phase. Only the retry port changes between the first two designs. The third also removes per-tile caps while keeping the same wait decisions.

Each mask supplies half of all read slots. Cross every read phase with both write phases of `01` and all five commit phases of `00001`. First run each start clean. Then suppress one otherwise accepted retry read per run. Match by generation, target tile, panel, byte offset and width, and verify payload equality. The clock can differ. Each start contributes 17 such runs. Elapsed time includes all three jobs and the final commit. A miss means more than 479 clocks.

| Read mask | Retry trials | Shared capped | Split capped | Split full | Worst clocks, shared → split capped |
| --- | ---: | ---: | ---: | ---: | ---: |
| 000111, burst | 1,020 | 677 | 425 | 420 | 506 → 496 |
| 00001111, new burst | 1,360 | 977 | 242 | 155 | 496 → 486 |
| 001101, fitted | 1,020 | 113 | 16 | 0 | 483 → 483 |

The middle three columns count late trials. With caps unchanged, the split design saves 252, 735 and 97 deadlines respectively and loses no previous pass in these trials. Clean misses in shared, split and split-full order are 32/24/24 of 60, 53/10/4 of 80 and 0/0/0 of 60 respectively. Some starts already miss before injecting a fault. These counts describe a finite sweep with equal weight per case. They do not estimate field probabilities.

## A limit on shared-port control

For `000111`, allow a controller to know the exact future loss and choose a new wait and five limits for each case. This deliberately optimistic reference still misses **633 of 1,020** deadlines and **30 of 60** clean starts. Of the 252 cases recovered with split channels, 208 miss even at this shared minimum.

* The six tiles need 4, 2, 4, 2, 3 and 2 new input bytes including staged prefixes. They occupy the mesh for 4, 4, 4, 4, 2 and 2 clocks and write 16, 16, 16, 16, 8 and 8 bytes respectively.
* A cap above the next tile's demand or three bytes cannot help. Enumerate all 432 distinct effective vectors bounded by (2, 3, 2, 3, 2). For a given read and write phase, count eligible slots for each read, including one extra grant for the lost byte. A held read must finish before stores begin. Take the earliest final store because an earlier commit request can always use the same or an earlier slot.
* The joint period is lcm(6, 2, 5) = 30. An additional full period repeats all service phases and adds 30 clocks. Waits 0 through 29 suffice. This minimum applies only to this shared protocol, fixed layout, order and cut time.
* As a diagnostic, substitute just the reset time from the corresponding fitted-mask start. Keep the burst suffix on its absolute clock. The informed minimum then misses 304 retry trials and 11 clean starts. The reset shift rescues 329 trials and loses none. This counterfactual changes both elapsed prefix time and suffix phase. It is not an achievable controller result.

## Replay a counterexample

Run from the project root. The selected cap row is repeated across all addresses for this one example. The complete sweep uses the original table.

```sh
make all
table=2:3:0,2:3:0,2:3:1,2:3:0,2:3:1,2:3:0,2:3:0,2:3:1,2:3:0,2:3:1,2:3:0,2:3:1,2:3:1,2:3:0,2:3:0,2:3:0
for ports in 1 2
do
  tick=365
  if [ "$ports" = 2 ]; then tick=334; fi
  ./build/arrayscope --resume 1 --replace 1 --retain 1 --trace 1 --audit-output 1 \
    --size 2 --order row --cache 2 --stage 3 --capacity 188 --stalls 1 \
    --bandwidth 1 --read-ready 000111 --write-ready 10 --commit-ready 00100 \
    --update-split 2:3 --switch-cost 2 --reset-after 5 --read-bits 3 \
    --retry-table "$table" --repeat-after 6 --prepare-pair 1 --retry-caps 2,3,2,3,2 \
    --retry-ports "$ports" --deny-read-at "$tick" < examples/blind.txt \
    | python3 -c 'import json,sys
v=json.load(sys.stdin)
print(v["stats"]["cycles"],v["trace"][v["denied_read_at"]])'
done
```

Both runs reset at clock 285. The shared port holds tile 2 input B[0] from 365 until acceptance at 369, finishing in **488** clocks. The split design holds that same byte (0x53) while writing 0xf8 at 334. It accepts 0x53 at 335 while the next write waits, finishing in **478** clocks. The two runs lose the same logical input grant. Different relative positions in the burst are part of the scheduling effect.

## Reproduce the comparison

```sh
make check
python3 -B examples/burst_bound.py --audit
python3 -B examples/ports.py
python3 -B examples/port_view.py
```

The optional [bound audit](../examples/burst_bound.py) compares 12 phase pairs × 432 vectors × 18 cases against an independent calendar and replays all 1,080 chosen schedules in C++. The [sweep](../examples/ports.py) executes 10,800 C++ runs including clean controls. The [checker](../verify/retention.py) compares every clock with independent store reservations overlaid by input service, plus numerical results, storage, counters and publication. The [exporter](../examples/port_view.py) checks the frozen viewer data and replays the illustrated cases. Run it with `--write` only to regenerate the data. Open `ports.html` locally with the examples directory beside it.

## Cost and scope

The split design raises peak aggregate payload bandwidth from one to two bytes per clock. It lets reads continue during stores and permits two acceptances on one edge. This comparison cannot assign the savings to just one of those effects. Concurrent offers need independent stable sources or holding registers, addresses and control. The payload budget excludes this logic. Fixed service masks assume no bank conflicts or shared downstream bottleneck. All results are cycle-model outputs. RTL timing, area, power and hardware throughput remain unmeasured.
