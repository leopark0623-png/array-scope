# A read can take a write slot

[Open the comparison](../cache-boundary.html#stage) · [Model overview](../README.md) · [Serial reference](CACHE_BOUNDARY.md)

A one-byte read seems cheap when the array can issue it during a multiply. What happens if the port refuses it? With a single shared port, the read still owns the next clock. The first store may have to wait.

## Reproduce the reversal

Use a C++17 compiler, Make, Python 3.10+ and Node.js 18+. From the project directory run

```sh
make staging-watch-check
printf '1 2 2 1 1 2 3 2 3\n' | build/flight --trace 1 --resume 1 \
  --size 1 --cache 2 --bandwidth 1 --read-ready 101 --write-ready 10 \
  --stage 2 --check-advance 3 --skip-final-prefetch 1
```

The last command should produce 25 clocks, a result of `[[4,6]]` and a null `advance_watch.first`. Set the last flag to 0 for eager issue. Then change the write mask to 01 and try both policies again. For an offline replay, open the downloaded HTML file locally and select **Flip 10 / 01**.

The synthetic workload multiplies `[1,1]` by `[[2,3],[2,3]]` on a single processing element with two cache slots. Both tiles use the same A panel. Each run reads six bytes and writes eight. Masks repeat from clock zero, with 1 meaning ready. All table entries are elapsed model clocks.

| Read | Write | No stage | Eager 1 B | Eager 2 B | Skip 2 B |
|---|---|---:|---:|---:|---:|
| 101 | 10 | 27 | 25 | 27 | 25 |
| 101 | 01 | 28 | 28 | 26 | 28 |

At clock 6 both two-byte policies fetch the first B byte for tile 1. Eager offers the second on the last advance of tile 0 at clock 7. The port refuses it, so the offer stays valid through acceptance at clock 8. Skip defers that byte until after the stores.

- With **10**, Skip can store at clock 8. Eager misses that slot and waits for clock 10.
- With **01**, the first store can only succeed at clock 9 for either policy. Eager has already finished loading B. Skip still needs another read.

Across the nine read masks and nine write masks in [the sweep](../examples/staging_watch.py), Skip wins once, ties 69 times and loses 11 times at two bytes. The 324 traces include both smaller capacities. These counts describe one workload and a fixed mask set. Eager remains the default.

## What the check sees

[Mode 3](../src/advance_watch.hpp) reconstructs the current and next tile from the visit order and cache recency. It predicts which complete beat fits in the remaining staging space, its owner and offset, and whether the mask permits acceptance. Only accepted bytes contribute to the A-then-B prefix. After the last advance, a blocked offer must finish before C takes over. No new offer can start during that wait. A reset discards the prefix and outstanding offer and leaves the mask phase tied to absolute time. Skip suppresses only a fresh launch on the last advance and requires mode 3 with positive capacity.

[The Python reference](../verify/staging.py) partitions a serial, always-ready schedule into queues of reads, mesh actions and writes. It fills spare bus slots from the next queue and compares each transfer including payload, plus the mesh sampling times and enables. It ignores the controller's reported phase and buffer fill. A direct matrix product checks the result separately.

A temporary build changes the controller at 28 blocked tile boundaries found in 144 control runs. Withdrawing a held offer changes the panel on the very next clock in all 28 cases. Forgetting the newly accepted bytes causes 17 offset mismatches and 11 action mismatches when demand resumes. All 56 faulty runs still produce the correct matrix and pass the arithmetic guard. The timing monitor and Python agree on every first divergence. [Regression tests](../tests/test_staging_watch.py) also cover resets, clipped tiles, corrupted records and an offer blocked before the final advance.

This experiment covers simple periodic service on an unbanked port. It does not model separate request and response channels or prove performance on hardware. The timing monitor checks transfer metadata. Payload validation is a separate Python check. No RTL simulation or synthesis is claimed.
