# Two openings, opposite outcomes

On a 3 × 4 by 4 × 3 multiply, keeping two returned partial sums avoids
two memory reads. Why can that cost six clocks? The answer depends on
**when** the return lane opens. Each mask below allows two replies per six
clocks. The leftmost bit applies at edge zero and the pattern repeats.

| Mask | Policy | Reads | Base | Alignment | Contention | All read waits | Total clocks |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 101000 | One copy | 12 | 36 | 5 | 18 | 59 | 172 |
| 101000 | Two copies, evict younger | 10 | 30 | 17 | 18 | 65 | 178 |
| 100100 | One copy | 12 | 36 | 4 | 18 | 58 | 172 |
| 100100 | Two copies, evict younger | 10 | 30 | 4 | 18 | 52 | 166 |

![Of the six clocks saved on read latency, twelve are lost to alignment](../examples/reload_wait.svg)

These rows use write delays of four clocks in both jobs and a three-clock
external read delay. The [cancelled job](SPARE.md) leaves two writes pending
at edge 17. Both masks give the same time for one copy. With uneven spacing,
two copies add 12 alignment clocks. With even spacing, this penalty disappears.
The total includes cancellation, setup and publication. Compare policies
within each mask first. The mask also affects descriptor timing.

## Reproduce it

Extract the ZIP and open [the offline comparison](../trace-reader.html#reloadWait).
Select **Uneven spacing**, then **Even spacing**. Expand **Inspect physical
read tags** to see each response. Select **Reverse the victim choice** to
load a separate workload with varying delays.

From the project root use C++17, Make, Python 3.10+ and Node.js 18+.

```sh
make reload-wait-check
python3 -B examples/reload_wait.py --case 101000 4
python3 -B examples/reload_wait.py --case 100100 4
python3 -B examples/reload_wait.py --reverse
```

The CLI prints every tag for any grid case. The page embeds detailed
tables for old delay 4 and the reversal. To rebuild the saved data and
figure, run `python3 -B examples/reload_wait.py --write` and then
`node tests/reload_wait.cjs --write`.

## Account for every waiting clock

For each physical read, [the checker](../verify/reload_wait.py) matches
the request to a reply by tag. It uses four edge numbers.

- **Issue** is the accepted request. **Due** adds the configured base delay.
- **First open** is the first enabled return edge at or after due. Alignment
  is first open minus due.
- **Reply** is the actual retirement. Contention is reply minus first open.
  If a store wins the first opening, the closed clocks until the next
  opening also count toward contention.

The three terms sum to the number of blocking read records (`J`), including
the reply edge. A local hit still uses one reload edge. For mask 101000
with two copies, tag 12 issues at 72, is due at 75 and first qualifies at
78. Store 11 takes that opportunity. Tag 12 returns at 80, so its eight
clocks split into 3 + 3 + 2. The last read, tag 26, issues at 168 and is
due at 171. It gets the first opening at 174, giving 3 + 3 + 0.

The checker verifies the wait tag on every intervening edge and the
winner at every eligible opening by earliest due time, then lowest tag.
An injected opening at 63 with no winner fails even though the saved
matrix and total clocks are unchanged. An independent [Python schedule](../verify/posted.py)
checks the C++ events, while [word provenance](../verify/spill_source.py)
and [occupancy replay](../verify/spare.py) check data selection and storage.

## Change only the victim

Both two-copy controllers share three 8-byte request slots and six bytes
of operand storage. Output staging is separate. Both reject a third clean
return and give requests priority. When one of two clean entries must go,
`spare` evicts the younger return and `recent` evicts the older one. The
[C++ implementation](../src/posted.hpp) uses the same ordered pair of slot
references. A fixed alternative needs no new history bits. Supporting both
at runtime requires a policy select and may affect the slot selection path.

At edge 50 with 101000 and delays 4 / 4 the clean tags are 4 and 5.
At 53 the same external read forces the first choice. Keeping tag 4
permits a hit at 69. Keeping tag 5 loses that hit and eventually costs
180 clocks versus 178. The one-copy control without width preference
matches the original one-copy policy throughout this grid.

## How far does the result extend?

The [generator](../examples/reload_wait.py) covers all 15 masks with two
openings in six clocks and old write delays 4, 6, 9, 13, 23, 41 and 64.
Reset follows the clipped store, so its edge varies from 15 to 19 across
masks. All four policies in each comparison have the same prefix through
reset, two outstanding writes, the same logical work and the same output.

| Cyclic gaps | Cases | Two copies faster than one | Slower |
| --- | ---: | ---: | ---: |
| 1 and 5 | 42 | 10 | 32 |
| 2 and 4 | 42 | 0 | 42 |
| 3 and 3 | 21 | 21 | 0 |

Each difference is six clocks. Evicting the older return loses to evicting
the younger by 2 to 15 clocks in all 105 comparisons. In 240 additional
cases with two new shapes, 15 masks and eight nonuniform delay profiles,
it ties 10 times and loses 230 times, by up to 66 clocks. The younger-victim
policy beats one copy in all 240. Delays advance on every logical transfer,
including a hit, and restart on reset. Suppressing a read cannot shift
all subsequent delays.

A **separately searched counterexample** rules out a universal ordering.
For 2 × 6 by 6 × 4 with mask 000101 and repeating logical delays
6, 5, 5, 18, 18, 7, the older-victim policy issues 12 reads versus 11
but wins 271 to 277 clocks. Its base, alignment and contention changes
are −5, +3 and −4. Which accesses miss matters when costs vary.

These synthetic schedules use depth one, one bank, serialized loads,
no reset during a physical read and no other lane reservations during
read waits. The accounting convention assigns interaction costs to
contention after the first opening. It does not predict a different
schedule by subtracting clocks from one trace. Each comparison reruns
the model. Hardware timing and area remain unmeasured.
