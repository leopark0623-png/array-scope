# When losing one read costs fifteen clocks

[Try the offline experiment](../disturbance.html) · [Three synthetic matrices](../examples/blind.txt) · [Controller before injection](FEEDBACK.md)

The original controller meets a 479-clock deadline at all 60 periodic starts. Does it tolerate the loss of even one read slot? **385 of 3,190 single denials miss the deadline.** The worst completion takes 484 clocks. Changing the retry table can recover a few cases. Most of the failures persist even if the controller remembers its clean action.

## Reproduce the first failure

From the project root, build the simulator and run offset (3, 0, 2). The table stores cache slots, staging bytes and idle clocks at each address.

```sh
make all
table=2:3:0,2:3:0,2:3:1,2:3:0,2:3:1,2:3:0,2:3:0,2:3:1,2:3:0,2:3:1,2:3:0,2:3:1,2:3:1,2:3:0,2:3:0,2:3:0
./build/arrayscope --resume 1 --replace 1 --retain 1 --trace 1 --audit-output 1 \
  --size 2 --order row --cache 2 --stage 3 --capacity 188 --stalls 1 \
  --bandwidth 1 --read-ready 101001 --write-ready 01 --commit-ready 00100 \
  --update-split 2:3 --switch-cost 2 --reset-after 5 --read-bits 3 \
  --retry-table "$table" --deny-read-at 0 < examples/blind.txt
```

Remove `--deny-read-at 0` for the clean run. To pin the old action with the read still denied, set all 16 wait fields to zero. The first A beat remains valid with identical data through its acceptance at clock 2. The reset follows the fifth accepted byte of the update. A different reset time is part of the response to the disturbance.

| Run | First three handshakes | Reset edge | Address | Wait | Elapsed clocks |
| --- | --- | ---: | ---: | ---: | ---: |
| Clean | 101 | 276 | 10 | 0 | 473 |
| Denied, pinned | 001 | 280 | 2 | 0 | 478 |
| Denied, original table | 001 | 280 | 2 | 1 | 483 |

The lost grant adds five clocks with the original action pinned. Changing the decision adds five more as the retry reaches different service windows. The pinned run uses the clean trace for diagnosis. A live controller has no access to that trace.

## Separate service loss from a changed decision

Start with the 2 × 2 signed mesh, row order, 187 B of reserved payload under a 188 B limit, and the original masks 001101, 010101 and 00001. Rotate them independently over their primitive periods of 6, 2 and 5. At each start, list every accepted A or B beat, including prefetch and retry. Fifty starts have 53 beats each and ten have 54. Rerun from launch once per beat with just that service slot removed. The port holds the offer and every mask keeps advancing. This sampling gives each accepted beat equal weight.

| Injection clock | Trials | Action changes | Late | Late with pinned action too |
| --- | ---: | ---: | ---: | ---: |
| 0 through 2 | 90 | 55 | 16 | 3 |
| 3 onward | 3,100 | 0 | 369 | 369 |
| Total | 3,190 | 55 | 385 | 372 |

The first failure is ordered by denial clock, then lexicographic offset. Zero denials produce no misses, so a single denial is minimal. For a case with no action change, choose **+15 clocks**. At (5, 1, 4), a prefetch moves from 267 to 268. Total time rises from 466 to 481. Pinning the action cannot help here. This control alone does not establish whether some other action could succeed.

## What can a longer history repair?

Keep all three layouts at two slots and three staging bytes. Index the wait table by the first *n* read acceptance bits, oldest first, then reset parity. The input to the controller excludes the offset, denial time and future masks. Extend the original three-bit table by ignoring extra history bits initially. Preserve the action of every clean address. For every other address, replay both legal waits (0 and 1). Flip the decision only when it recovers more deadlines than it loses. **Protect passes** also forbids any new miss. These independent per-address choices minimize misses under the respective constraints. Ties retain the original bit.

| Read bits | Wait bits in dense table | Misses protecting passes | Minimum misses | Recovered / newly late at minimum |
| ---: | ---: | ---: | ---: | ---: |
| 3 | 16 | 385 | 383 | 3 / 1 |
| 4 | 32 | 383 | 380 | 6 / 1 |
| 5 | 64 | **379** | **377** | 9 / 1 |
| 6 | 128 | 379 | 377 | 9 / 1 |

**Collision A** denies clock 0 at (3, 0, 4). **Collision B** denies clock 3 at (0, 0, 4). Both report 001001 and reset at 280. Their immediate / delayed completion times are 476 / 481 and 481 / 471, respectively. Even a controller given the exact reset time and all six bits must miss at least one. The minimum-count policy changes five-bit row 8 to immediate retry, saving three deadlines and losing B at this address. The protected policy leaves that row alone.

The [generator](../examples/disturbance.py) pairs fixed-action replays for 60 clean starts and 180 denials before clock 6. Later denials have a clean read prefix, and both parities of each clean history retain their original action. Therefore later trials can reuse the original trace for scoring. The generator checks this invariant and runs both five-bit tables through C++ for all 240 paired cases. The optional [full replay](../examples/replay_repairs.py) separately runs both tables on every clean and disturbed case.

## Verification and limits

```sh
python3 -B -m unittest discover -s tests -p test_disturbance.py -v
node tests/disturbance.cjs
make check
python3 -B examples/replay_repairs.py
```

The [independent calendar](../tests/test_stream.py) finds the next available slot in a repeated mask. The [checker](../verify/retention.py) compares every edge including pending bytes, cache occupancy, reset and visible output, and verifies the published matrices. The [viewer tests](../tests/disturbance.cjs) recompute both choices per table cell and cross-check clean cases against the earlier experiment.

The synthetic sweep fits and scores on the same finite set. Counts are workload-specific and give no field failure probability. Only one read loss is allowed. Write and publication service remain periodic. The bit count covers dense wait decisions only. Decoding, counters, routing and capture logic are extra. Lookup consumes no extra model clock. RTL timing, synthesized area and device performance remain unverified.
