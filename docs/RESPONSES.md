# The read that faster execution misses

[ArrayScope](../README.md) · [Offline comparison](../responses.html) · [38 simulated runs](../examples/responses.csv) · [Reproduction script](../examples/response_study.py)

A synchronous bank produces its data after the request edge. A one-packet register can hold that data until the mesh accepts it. Should a bank be allowed to issue the next read on the edge that frees the register?

## Replay the counterexample

Extract the project ZIP and open `responses.html` locally. Both sides multiply the same [3 × 2 and 2 × 9 matrices](../examples/response-turn.txt) on a 5 × 5 mesh. The external port accepts reads every fifth clock and writes every third, both starting at zero. B +4 means byte offset 4 in the next B panel during the first tile's prefetch.

1. Select **Refill**. At clock 37, both designs consume the packet issued at 36. Elastic also issues four lanes. Serial waits until 38.
2. Jump to **Clock 50**. Serial completes its outstanding prefetch at B +4 during drain. Elastic completed its last prefetch at 45 and began storing C at 46. Its first write transferred at 48. At 50 it is waiting to write C +2. The stage holds 6 bytes in serial and 4 in elastic.
3. Jump to **Clock 140**. Serial demands B +6. Elastic needs B +4 first, then B +6 at 145. The first accepted store for the second tile shifts from 153 to 156.
4. Switch to **Every third clock**. The elastic packet issued at 38 stays valid at 39 and 40, while the bus still accepts B at 40. Both consume the response at 41, though serial issued its packet at 39. Now both jobs take 235 clocks.

| Always-ready local return | Load | Mesh stalls | Mesh advances | Drain | Store | Total |
|---|---:|---:|---:|---:|---:|---:|
| Serial | 38 | 11 | 15 | 1 | 158 | 223 |
| Elastic | 46 | 2 | 15 | 1 | 162 | 226 |

The extra 8 load clocks and 4 store clocks outweigh 9 saved stalls. Both runs move 24 input and 108 output bytes. Sweeping all five read phases against all three write phases gives 10 elastic wins and 5 serial wins on this job. These are exhaustive offsets for these two periodic masks only. The extra pair with local mask `001` is excluded from that count.

## When refill pays off

The [24 × 9 × 24 job](../examples/scale-24x9x24.txt) uses an 8 × 8 mesh, eight banks per side, A skew 1, B skew 0, a 5-byte bus, a 3-byte copy port and a 20-byte stage. Both external directions are always ready. All nine tiles together issue 144 packets, advance 207 times, read 720 bytes and store 2,304 bytes.

| Local ready mask | Serial clocks | Elastic clocks | Blocked returns, serial / elastic | Overlapped issues, elastic |
|---|---:|---:|---:|---:|
| `1` | 935 | 800 | 0 / 0 | 135 |
| `01` | 935 | 935 | 0 / 135 | 135 |
| `11110000` | 1,190 | 935 | 255 / 135 | 135 |

With no local backpressure, refill saves **14.44%** of the serial job clocks. Only the first issue per tile pays a startup bubble. Alternating readiness absorbs every saved edge. For this workload the same-clock reference takes 791 clocks. The registered totals equal 791 + packets − overlaps + blocked clocks. The first experiment shows why that equation cannot predict jobs whose bus phases change.

The input payload budget here is two 72-byte slots, 20 stage bytes, 16 lane latches and 4 fragment bytes. Both registered designs add up to 16 response bytes, taking this budget from 184 to 200 bytes. This excludes routing, control, address and valid bits, the mesh and output storage. Elastic needs a decision about which banks to issue on the same edge as acceptance. This model does not price that control path or estimate its impact on maximum frequency.

## Run it

From the project root with a C++17 compiler, Make, Python 3 and Node.js installed, run

```sh
make
python3 -B examples/response_study.py --check
python3 -B -m unittest discover -s tests -p test_responses.py -v
node tests/responses.cjs
build/arrayscope --resume 1 --order snake --recycle 1 --split-words 1 \
  --size 5 --banks 6 --bandwidth 2 --copy-width 4 --copy-order first --stage 7 \
  --read-ready 10000 --write-ready 100 --response elastic --response-ready 1 \
  --trace 1 --inspect 1 --tap 1 < examples/response-turn.txt > elastic.json
```

Change `elastic` to `serial` for the comparison. Omit both response options to reproduce the original same-clock behavior. For the larger job use `--size 8 --banks 8 --bandwidth 5 --copy-width 3 --copy-order idle --stage 20 --skew-a 1`, set both bus masks to `1` and change the input file. CSV masks are strings with significant leading zeros. The columns `early_B`, `read_B`, `write_B` and `register_B` use bytes.

## Clock contract

* Use the [banking configuration](BANKING.md) with an explicit copy width. Each operand has its own single-port banks. Each selected bank supplies one signed byte. A packet contains all grants from one issue clock. Its maximum payload is twice the smaller of mesh width and bank count.
* The packet issued at t becomes valid at t + 1. `--response-ready` defaults to `1` and repeats 1–64 bits from global clock zero, with at least one open slot. A blocked packet holds its tag and data and prevents new issues. The separate external port, fragment writer and prefix copier may still progress.
* Acceptance moves the bytes into lane latches and clears the packet. Only a complete diagonal advances the mesh. Flush steps with no inputs need no packet. A slot can be released after the final injection for that operand. Neither mode carries a packet across tiles.
* Serial leaves the issue port idle during acceptance. Elastic may refill from the same diagonal or start the next one. A programmed mesh hold prevents issue into that next step until the hold has passed.
* `grants` records requests. On a `mac` row those requests address the next step in elastic mode. The presence of `response` means valid. Its fields are the issue clock, ready bit and signed lane/value pairs. `responses.blocked` counts blocked return clocks separately from external `stats.blocked`. `banking.waits` counts extra arbitration rounds only.

## Verification boundary

The [queue calendar](../verify/banking.py) groups coordinates by diagonal and bank and reserves the first eligible return clock for each round. [PE replay](../verify/residency.py) checks the schedule against signed partial sums. [Storage replay](../verify/recycle.py) rebuilds held packets from accepted bytes and physical addresses. The [tests](../tests/test_responses.py) mutate the packet, delay the last response before reuse, exercise a fragment write during backpressure and check both modes on 96 seeded schedules. The [viewer test](../tests/responses.cjs) compares all 919 displayed clock records with fresh compiled runs.

These are synthetic software simulations. This local register has a single outstanding packet with fixed minimum latency. The [two-credit bank model](CREDITS.md) permits speculative reads while the return port is blocked. [Reset during a pending read](BANK_RESET.md) is covered for a local return register. [Shared returns](RETURN_PATH.md) allows one obsolete packet to overlap a new request. Multiple active reads per job, RTL equivalence, synthesis and physical timing remain open.
