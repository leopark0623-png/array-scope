# When is the return port free?

[Back to ArrayScope](../README.md) · [Open the offline replay](../retirement.html) · [Run the sweep](../examples/retirement.py)

The consumer can read a committed matrix while the memory interface still owes a cancelled reply. A controller that frees all return storage on commit can lose that reply's ownership. The [single-reset experiment](RESPONSE_RESTART.md) stops at commit. Here the same C++ return path keeps running until the old packet leaves.

![At lag 13 commit and quiet coincide at 91. At lag 14 commit moves to 27 and quiet to 88.](../examples/retirement.svg)

## Reproduce the one-clock change

Run from the project directory with a C++17 compiler, Make, Python 3 and Node.js.

```sh
make retirement-check
python3 -B examples/retirement.py --lag 13
python3 -B examples/retirement.py --lag 14
python3 -B examples/retirement.py --reply 10000000 --lag 64
```

For the first two runs, select tagged recovery and the sparse READY mask in the replay. Step through clocks 24, 27 and 88. All clocks are zero-based. **Commit** publishes the complete result. **Quiet** is the first edge at or after commit that leaves no outstanding reply. A temporarily idle port can still have a packet in flight.

| Old latency | Cancelled reply due | Old reply discarded | Live reply accepted | Commit | Quiet | Clocks after commit |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 13 | 24 | 24 | 88 | 91 | 91 | 0 |
| 14 | 25 | 88 | 24 | 27 | 88 | 61 |

The synthetic product is −128 × 127 = −16,256 on a 2 × 2 mesh with four banks and a 4-byte beat. The replacement issues at clock 11. Reset at 12 cancels that packet and the tagged retry issues at 23. The latency table uses the selected delay for issues at phase 11 of 64 and one clock elsewhere. READY pulses at phase 24 of 64.

At latency 13 both replies need clock 24. The older issue wins the tie. At latency 14 the live reply gets that slot, leaving the cancelled reply held from 25 until acceptance at 88. The consumer gains 64 clocks, but the system reaches quiet just three clocks earlier. After commit, clocks 28 through 87 hold the same payload and clock 88 discards it.

The third run separates arrival from acceptance. With READY every eight clocks and latency 64, tagged recovery commits at 27. It then spends 47 clocks with no offer, five with a held offer and one discarding the old reply at 80. Drain commits and reaches quiet at 91. Tagging saves 64 clocks to commit and 11 to quiet, at a cost of 8 versus 4 bytes of modeled reply payload capacity. This count excludes metadata and control logic.

## Trace contract and independent checks

Add `--trace-retirement 1` to a `build/flight` run using `--response-reset`. The default is off. The original trace, counters and `return_path.outstanding` describe the state at commit. The optional `retirement` object has two fields.

* `quiet_cycle` gives the absolute completion edge. If the packet left by commit, this equals the commit clock.
* `edges` covers commit + 1 through quiet inclusive. Each row records `cycle`, the visible generation in `visible` and pin `ready`. An offer adds `issued` and `lanes`. READY alone cannot retire an absent packet.

C++ compares the visible generation and the entire published matrix with the commit snapshot after every extra clock. The [Python audit](../verify/return_path.py) reconstructs the outstanding packet, starts at the later of its latched due clock and commit + 1, then rotates the READY mask to predict the first service edge. It checks every intervening row. The test also strips the extension and compares the original record with tracing disabled. Supply `--baseline PATH` to the Python script to compare against an earlier flight binary.

The sweep covers 360 short tagged jobs and 320 pairs of drain and tagged runs across five masks and 64 delays. In the short set, 294 jobs retain a cancelled packet at commit. The replay and graph are checked against generated records. Node exercises the controls with a mock DOM.

This software experiment admits no additional work during retirement. It covers one cancellation with periodic READY and bounded latency. Repeated cancellation, reuse under contention, RTL timing and physical measurements remain outside this experiment.
