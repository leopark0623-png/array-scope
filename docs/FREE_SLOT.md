# When should a retry see a free slot?

[Back to ArrayScope](../README.md) · [Two cancellations](DOUBLE_RESET.md) · [Timing reference](../examples/free_slot.py) · [C++ batch runner](../tests/free_slot.cpp)

## Run it

From the project directory with a C++17 compiler, Make and Python 3.9 or newer, run the four examples first. The full target also checks the summary table and runs the protocol tests.

```sh
make build/flight
python3 -B examples/free_slot.py --chart-only
make free-slot-check
```

## Paired results

Each pair holds all inputs fixed except the free-slot feedback. Shifted counts grants postponed by one clock. Earlier, equal and later compare the registered commit against the direct commit. The last column gives the minimum and maximum observed difference in model clocks.

| READY set | Rule | Pairs | Shifted | Earlier | Equal | Later | Difference |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| single | first | 133,120 | 91,364 | 0 | 131,753 | 1,367 | 0 to 66 |
| single | all | 133,120 | 132,009 | 996 | 131,146 | 978 | -64 to 66 |
| multiple | first | 29,824 | 0 | 0 | 29,824 | 0 | 0 to 0 |
| multiple | all | 29,824 | 20,406 | 518 | 22,835 | 6,471 | -64 to 66 |
| three | first | 41,664 | 24,804 | 76 | 40,175 | 1,413 | -60 to 62 |
| three | all | 41,664 | 41,664 | 1,683 | 36,448 | 3,533 | -62 to 64 |

- **single** uses one READY pulse at every possible phase for each period from 1 to 64.
- **multiple** uses every bit string of length 2 through 8 containing at least two pulses. Repeated shorter patterns count separately.
- **three** places exactly three pulses in 64 clocks, covering all 41,664 combinations.

For each mask, let the first two bank grants occur at clocks A and B. A cold reset at zero is followed by resets at A + 1 and B + 1. The same job runs again. Bank latency is one clock except at phase A modulo 64. The first two sets sweep that entry from 1 to 64. The third set fixes it at 60. Counts describe these inputs only. The first two sets alone miss every case where registration helps the first-free rule.

## Why the sign flips

![Registered permission adds 62 clocks or saves 60 at the same READY duty](../examples/free-slot.svg)

Both examples cancel grants 11 and 23 at clocks 12 and 24. The younger packet is due at 24 and the older one at 71. The next two READY pulses discard them in that order. Loads for the retry would allow a grant as early as 35.

1. With pulses at 10, 11 and 12 modulo 64, the two discards occur at 74 and 75. Direct reuse at 74 produces a reply due at 75. It waits behind the older cancellation and transfers at 76. Registration moves the grant to 75, exactly the slow phase. The reply is due at 135 and transfers at 138.
2. Move all three pulses one clock later. Now direct reuse is at 75. Registration moves the grant to 76 while the second discard uses the port. The new reply is due at 77 and takes the last pulse. Commit moves from 141 to 81.

## Model contract

Append `--register-free 1` to a [double-reset command](../examples/double_reset.py) for `build/flight` with `--response-resets T,U --trace-retirement 1 --refill-after first` or the corresponding `all` rule. Omit the switch or use zero for direct timing.

**First** requires one free slot. **All** requires both. Registering the feedback lets the third attempt see the transition on the clock after a qualifying discard. A slot free at the second reset is visible on the next clock under first. A subsequent discard leaves that permission intact. The JSON field `registered_free.eligible` records the earliest visible permission. Panel loading can delay the actual grant. Live response handling remains unchanged. The two four-byte return slots still hold at most eight payload bytes.

The sweep uses a 2 × 2 mesh, four banks, 4 bytes per input beat, elastic responses and a signed scalar product of −128 × 127. Read, store and commit READY masks are `10`, `001` and `01`. The runner checks −16,256 every time. The Python event schedule predicts eligibility, grant, live acceptance, commit, port quiet, peak occupancy and both discard identities and clocks. The four chart traces also pass through the full JSON calendar and a [port audit](../verify/return_path.py) that counts outstanding owners before each edge. [Tests](../tests/test_free_slot.py) cover larger matrices, malformed inputs and forged permission.

Registering permission could separate READY logic from grant selection. These software runs establish no change in clock frequency, area or power. The extrema are specific to the sampled workloads. No RTL simulation or physical measurements are included.
