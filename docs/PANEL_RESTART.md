# Why can losing more input bytes finish sooner?

[ArrayScope](../README.md) · [Offline comparison](../panel-restart.html) · [Trace checker](../examples/panel_restart.py) · [Earlier launch boundary](LAUNCH_RESTART.md)

A matrix engine reads a tile in chunks. When reset interrupts the load, the bytes already transferred still cost bus bandwidth. A held offer costs time but transfers no bytes. Keeping those two costs separate makes it possible to explain a surprising change in completion time.

## Reproduce the comparison

Extract the project ZIP and open `panel-restart.html` locally. Change the read width, then move the reset slider. The chart highlights the selected clock. At clock 1 the table compares the first two choices. **Show 16 → 17** restores the example below.

With C++17, make, Python 3 and Node.js, run these commands in the project directory.

```sh
make panel-restart-check
python3 -B examples/panel_restart.py --width 2 --resets 16
python3 -B examples/panel_restart.py --width 2 --resets 17
python3 -B examples/panel_restart.py --width 2 --resets 16 17
```

The first two invocations are separate runs. The last one resets twice in the same run and discards 10 bytes in total. The second reset comes before another transfer.

## A held beat and a cancelled grant

The synthetic signed [3 × 3 input pair](../examples/launch_restart.py) runs on a 2 × 2 mesh with four banks, one response credit and tagged returns. The read and response READY patterns are `10` and `00101`. Write and commit use `001` and `01`. Latency repeats 1, 1, 5. Clock zero aborts the original job. All subsequent clocks are absolute, including commit.

At clock 15, the port holds the final two bytes of panel B (5 and −5). Reset at 16 cancels that transfer even though READY is high. Reset at 17 lets the transfer finish and cancels the first bank grant instead.

| Additional reset | A + B discarded | Total read | First retry transfer | First grant | First MAC | Commit |
|---|---:|---:|---:|---:|---:|---:|
| 16 | 6 + 4 B | 34 B | 24 | 35 | 42 | 153 |
| 17 | 6 + 6 B | 36 B | 20 | 31 | 32 | 141 |

The retry samples read READY one clock after reset. A low at 17 starts the longer response sampling path. A high at 18 takes the bypass. The four-clock lead at the first transfer changes the later alignment with response stalls. Both products have the same first row, `[-32507, 32508, -257]`. The checker compares every output element.

The following controls start a fresh replacement at the same external phases and add the reset offset back to its commit time. Only the retry policy changes.

| Retry policy | Reset at 16 | Reset at 17 |
|---|---:|---:|
| Registered read bypass | 153 | 141 |
| Shared response sampling without the read pin | 141 | 153 |
| Immediate launch | 141 | 141 |

The ordering depends on the launch policy and pin phases. This example gives no general reason to delay a reset.

## Contract and verification

The [driver](../examples/panel_restart.py) constructs the complete `build/flight` command. Use `--panel-resets` with 1 to 32 strictly increasing comma-separated absolute clocks from 1 to 99999 in the monitored replacement configuration. Use only one restart option. The older `--launch-resets` stops at the first accepted read. The panel mode extends the window through the first would-be bank grant of each attempt. A later reset is an input error. Reset takes priority on the edge itself. Each retry starts cold with the same replacement operands.

- The JSON array `panel_resets` records the interrupted generation, clock and accepted byte counts for A and B. The ledger counts actual tail lengths.
- `discarded_input_bytes` sums the ledger. It equals `stats.read_bytes` minus the fresh retry's traffic. The output counter `transaction.discarded_bytes` stays zero here.
- Python builds each first tile from matrix coordinates and predicts every offered payload and handshake using a separate launch model. It checks the suffix against a fresh C++ run with rotated pin and latency schedules, then checks the matrix against Python multiplication. The fresh run shares the simulator implementation. An optional `--baseline` supplies an earlier flight binary for those runs.
- The sweep covers 1,118 single interruptions and 256 seeded histories of two to eight interruptions. Directed tests include a one-byte tail, 32 retries, invalid clocks and deliberately corrupted traces. The 59 embedded records cover the signed example at 1, 2 and 4 bytes per transfer. The last legal clocks are 29, 17 and 13 respectively.

The check covers synthetic software traces and a simulated DOM. It does not validate browser rendering, cancellation after a grant, RTL timing or physical memory bandwidth.
