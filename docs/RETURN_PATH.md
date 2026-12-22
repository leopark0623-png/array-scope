# When an earlier restart finishes later

[ArrayScope](../README.md) · [Offline explorer](../return-path.html) · [All paired results](../examples/return-path.csv) · [Signed inputs](../examples/bank-reset.txt)

What if a bank has already sampled its operands when the accelerator resets? Waiting for the old response saves storage. Letting a replacement issue immediately can hide latency, but it changes which clocks serve subsequent reads. The two policies must publish identical values even after a different tile acquires the old storage.

## Try two reset clocks

Extract the project ZIP, open `return-path.html` and select **Earlier but slower** and **Earlier and faster**. Both use the same two synthetic 4 × 3 by 3 × 5 multiplies, four tiles on a 3 × 3 mesh and four banks per operand. Every replacement requests 22 packets. Times start at zero. Job length includes the original work through the successful commit.

| Reset | Policy | Obsolete issue → discard | First new bank issue | 36-clock reads | Total clocks |
|---:|---|---|---:|---:|---:|
| 128 | Drain | 124 → 160 | 160 | 12 | 687 |
| 128 | Tagged | 124 → 160 | 142 | 17 | 837 |
| 568 | Drain | 559 → 595 | 595 | 16 | 1,257 |
| 568 | Tagged | 559 → 595 | 580 | 12 | 1,107 |

A read issued at clock `t` becomes eligible after 1, 36 or 2 clocks according to `t % 3`. At reset 128 the first tagged read starts 18 clocks earlier. Both first requests hit the slow phase. The earlier reply then encounters a different phase of the five-clock ready mask. Over the whole replacement, tagging incurs five extra slow requests. At reset 568 it avoids four. Actual latency also includes backpressure and contention, so multiplying the slow-read count by 36 alone cannot predict the difference.

The original commits at 644. Across 645 reset positions and one post-commit control, tagging finishes earlier in 132 pairs, ties in 334 and finishes later in 180. In 336 pairs two packets are live at once. The counts describe one periodic workload. They do not estimate probabilities for physical memory.

## Reproduce from the project directory

Use a C++17 compiler, Make, Python 3 and Node.js. Change the policy to `drain` or the reset clock to 568 for the other rows.

```sh
make
build/arrayscope --resume 1 --order snake --size 3 --banks 4 --bandwidth 3 \
  --copy-width 1 --stage 3 --recycle 1 --split-words 1 --read-ready 101 \
  --write-ready 01 --response elastic --response-ready 10011 --reset-at 128 \
  --replace 1 --commit-ready 001 --trace 1 --inspect 1 --tap 1 --audit-output 1 \
  --return-path tagged --latency 1,36,2 < examples/bank-reset.txt > build/restart.json
python3 -B verify/stores.py examples/bank-reset.txt build/restart.json
python3 -B -m unittest discover -s tests -p test_return_path.py -v
python3 -B examples/return_study.py --check
node tests/return_path.cjs
```

Expect commit at 836 for the command above. The store audit compares 80 published bytes with an independently encoded matrix product. The study regenerates all 1,292 runs, checks partial sums and storage ownership, compares matched prefixes and checks both the CSV and the data embedded in the page. Omit `--check` to regenerate them.

## Ownership and timing

* Use `--return-path drain|tagged` and `--latency` together with registered bank responses (`serial` or `elastic`). Supply 1 to 64 comma-separated delays of 1 to 64 clocks each. The latency and ready patterns use absolute clock time through reset. Omitting both options preserves the [local register model](RESPONSES.md).
* Reset wins over issue, acceptance and commit. `cancelled.issued` identifies the read that lost local ownership. Memory retains the sampled payload even if its source addresses are rewritten. A fresh job may load while the old reply is pending.
* Drain blocks new bank reads until the obsolete packet is discarded, allowing issue on that same edge. Tagged allows one new read in flight alongside the obsolete one. The earliest eligible time wins the shared port, with ties going to the older issue. A held reply keeps priority. A stale reply may coincide with other work but never feeds the mesh.
* A trace row offers at most one of `response` and `stale`, each with `issued`, `lanes` and `ready`. Only accepted stale offers release the old packet. `responses.blocked` counts active response holds. The `return_path` summary records policy, latency, peak occupancy, discard clock (`drop`) and the old issue still live at commit (`outstanding`). A missing event has value −1. Simulation ends at commit even when an old packet remains.
* `payload_bytes` budgets one or two packets of `2 × min(mesh size, bank count)` signed bytes each, 6 versus 12 here. Metadata, routing, arbitration and timing costs are excluded.

## Independent checks and limits

The [calendar](../verify/banking.py) schedules bank rounds against available service clocks. A separate [identity audit](../verify/return_path.py) follows grants by full generation and issue clock. [Regression tests](../tests/test_return_path.py) compare every trace row and include 96 seeded jobs, equal deadlines, invalid settings and publication with a reply still outstanding.

For a slot-reuse witness, set delay 64 at phase 5 of a 16-clock period and 1 elsewhere. Reset at 175. The packet issued at 165 returns at 229, during replacement tile 1 with 36 provisional output bytes. Removing, duplicating or corrupting the stale record triggers a failure at 229.

This baseline supports one reset, same-shape replacement and one live read per generation. The [two-credit extension](CREDITS.md) adds a second live read and in-order collection. The [single-tile experiment](LATE.md) covers repeated resets and finite tag reuse separately. Shared-port RTL equivalence, synthesis and hardware measurements remain open.
