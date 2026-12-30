# Does issuing sooner finish sooner?

[ArrayScope](../README.md) · [Offline comparison](../response-restart.html) · [Python experiment](../examples/response_restart.py) · [Panel reset boundary](PANEL_RESTART.md)

A reset can invalidate an operand while the memory system still owes a reply. The array must keep the cancelled data out of the next multiply. **Drain** holds new bank requests until the old reply is discarded. **Tagged** can issue new work before that discard. Both use one return port. The tagged design reserves a second packet slot, which doubles modeled payload capacity from 4 to 8 bytes for this example. This count excludes control and tag bits.

![Difference in commit clocks for two periodic latency schedules](../examples/response-restart.svg)

## Reproduce the counterexample

Extract the ZIP and open `response-restart.html`. Choose **Tagged loses**, inspect clocks 40, 48 and 79, then switch the period to 62. Choose **Tagged wins** to inspect clock 143. With C++17, make, Python 3 and Node.js, run from the project directory.

```sh
make response-restart-check
python3 -B examples/response_restart.py --lag 24
python3 -B examples/response_restart.py --lag 24 --period 62
python3 -B examples/response_restart.py --lag 48
```

The signed synthetic 3 × 3 product uses a 2 × 2 array, four banks, four input bytes per beat and one live credit. The read mask is `10`. Response READY is high at multiples of eight. Write and commit masks are `001` and `01`. The registered launch gate uses mask 3, decision delay 2 and lookup gaps 1, 0. The first grant is at clock 15. Reset at 16 cancels it. A request issued at 15 or any whole number of periods later uses the selected latency. Other requests take one clock to become eligible. The port serves the earliest due reply first, breaking ties by issue time. Backpressure can extend that wait.

| Period | Slow latency | Drain commit | Tagged commit | Clocks saved by tagging |
|---:|---:|---:|---:|---:|
| 64 | 24 | 175 | 199 | −24 |
| 62 | 24 | 175 | 175 | 0 |
| 64 | 48 | 247 | 159 | +88 |
| 62 | 48 | 199 | 159 | +40 |

At latency 24, the tagged retry issues at 31 and advances at 32. Its grant at 32 produces a reply due at 33, ahead of the cancelled one due at 39. The live reply uses clock 40, so the old one waits until 48. Drain discards at 40 and issues on that same edge. With period 64, only the tagged schedule issues again at 79. That request becomes eligible at 103 and transfers at 104. With period 62, neither schedule hits another slow slot in this example.

At latency 48 and period 64, drain issues at 143 and has to wait until 192 for that reply. Tagged avoids the second slow slot. Across slow latencies 1 through 64, tagging finishes earlier in 30 cases, ties in 17 and loses in 17. At period 62 the respective counts are 39, 25 and 0. These are fixed synthetic sweeps. The counts do not estimate the frequency of such events in hardware.

## Reset contract

The [driver](../examples/response_restart.py) builds the complete `build/flight` argument list. In the monitored replacement mode with `--start-mask` and `--check-inputs 3`, **one** `--response-reset T` may follow the cold reset at zero. The first grant must already have issued. The first live reply must still be unaccepted at the start of T. Reset wins even on the would-be acceptance clock. Earlier or later cuts, lists of clocks and combinations with other launch reset options are input errors. The same replacement is retried. The older launch and panel reset windows are unchanged.

The JSON output identifies the cancelled grant by its absolute `aborted_issue`. The panel ledger counts accepted input bytes discarded on reset. A stale transfer consumes the port and cannot update a live operand. `return_path.drop` reports its disposal clock. If a short job commits while a cancelled reply is still pending, `drop` remains −1 and `outstanding` gives its issue clock. The trace stops at commit. Do not infer that the port is idle.

## Verification boundaries

Python assembles both launch sequences, predicts bank grants from matrix coordinates and schedules return slots on the absolute clock. It compares every trace row, all output words and the final commit. A separate queue audit reconstructs packet ownership from the grants. The lane monitor checks source clocks even when old and new operands have identical values.

The check covers 1,762 legal cut runs from the first clock after issue through acceptance, plus 128 paired chart points, directed rejection and corruption tests, and seeded serial and elastic cases. Some inputs overlap across checks. The embedded page runs in a mock DOM during testing. No RTL, browser rendering, silicon timing or area measurement is claimed. Multiple cancelled packets and resets after live acceptance remain outside this mode.
