# Eight bytes for outstanding requests or partial sums?

[ArrayScope](../README.md) · [Offline comparison](../duplex.html#pairs) · [Sweep results](../examples/pair-replay.csv)

One signed 1 × 3 row times a 3 × 3 matrix produces three outputs. At depth one the machine makes three passes. It processes two adjacent words together and the last word alone. A reset discards work but accepted memory requests still need a reply. Can spending eight bytes on a third spill queue entry beat keeping two 32-bit partial sums local?

![Six configurations under intermittent memory service](../examples/pair-replay.svg)

## Run both cases

Use C++17, Make and Python 3 from the project root. The interactive view uses bundled results. Open duplex.html locally and scroll to **Where should eight extra bytes go?** The controls select precomputed traces. The commands below show individual request and reply clocks.

```sh
make build/split-k
python3 examples/pair_replay.py
python3 examples/pair_replay.py --slots 3
python3 examples/pair_replay.py --keep
python3 examples/pair_replay.py --second 31 --read --slots 3
python3 examples/pair_replay.py --second 31 --read --keep
make pair-check
make pair-sweep
```

The quick check also uses Node.js. The sweep reruns 768 settings across three layouts and two bank policies, then compares the CSV and viewer data byte for byte. Regenerate reviewed fixtures with `python3 examples/pair_replay.py --write` and `node tests/pair_replay.cjs --write`.

## Timing evidence

The numbers below use alternating banks, a first reset at clock 12, and a response lane open at clocks 3, 7, 11 and so on. All ordinary requests have delay one. A delayed request becomes eligible after 64 clocks. Reported times are absolute publication clocks starting at zero. Each cell shows publication clock / total accepted spill requests, including cancelled work.

| Scratch allocation | Slow stores, reset 38 | Slow read, reset 31 |
|---|---:|---:|
| 20 B, two slots | 118 / 12 | 78 / 13 |
| 28 B, three slots | 110 / 14 | 78 / 13 |
| 28 B, two slots and first pair retained | 102 / 6 | 96 / 7 |

**Slow stores.** Delay the first write of the last output in jobs 0 and 1. At 20 B both slots hold cancelled stores until the first reply at 75. The third slot lets the final job write the first pair at 48 instead of 76. Full-queue stalls drop from 40 to 4, but 26 clocks now count as address conflicts. Keeping the first pair avoids those external accesses altogether. It finishes eight clocks earlier than the three-slot layout, even with 35 full-queue stalls.

**Slow read.** Delay only job 1's pass 1 reload of the last word. At clock 30 the two-slot layout with local sums requests that word. The three-slot layout requests the first pair instead. Reset at 31 prevents the latter from ever requesting the slow word. The retained layout gets its last useful reply at 63 but must retire the cancelled read at 95 before publishing at 96. Its seven requests take 18 clocks longer to finish than the other layout's thirteen. Both publish `[-122, -258, 1395]`. The two examples vary reset time and delay placement. To isolate the delayed read, leave reset at 31 and vary the delay alone. At delay one the retained layout publishes at 66 and the three-slot layout still publishes at 78. At delay 64 the ranking reverses.

![Read reversal with a reset at clock 31](../examples/pair-read.svg)

## How to check the comparison

- Four bytes stage the input panels. Each slot and the retained pair cost eight modeled payload bytes. The 28 B rows share the same budget. External storage is separate, 256 words per bank. Control logic, tags, area, energy and timing closure are outside this model.
- The [replay compiler](../examples/pair_replay.py) keys service by job, pass, logical word offset and direction. Physical bank rotation leaves the key unchanged. It uses the Python calendar to count the accepted prefix before each reset, then concatenates those prefixes with the final schedule for the existing C++ posted port. No job can issue more than eight requests here. The list never wraps.
- The C++ trace must match the independent Python reference and recovery bounds. A second monitor reconstructs pre-edge queue occupancy, full-before-conflict stalls, bank addresses, clipped widths, direct prefix dot products, mask eligibility, cancellation and reply ordering. The [tests](../tests/test_pair_replay.py) deliberately corrupt a delay, stall reason and unused return lane.
- The CSV compares alternating against single banks within each layout. Positive saved clocks favor alternating banks. The last four columns compare retention against three slots using alternating banks only. Positive savings favor retention. The 512 write settings use resets 23 or 38. The 256 read settings use reset 31. Each group covers two masks, two offsets and delays 1 through 64. Only issued requests consume service.

These are synthetic experiments with one clipped shape, a dedicated reply lane and fixed request grants. The offline compiler assumes this exact pass order. A different memory controller or workload can change the ranking.
