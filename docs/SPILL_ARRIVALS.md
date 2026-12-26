# How many replies can arrive while the array is stopped?

A trace writer blocks installation of a replacement matrix. Four partial-sum stores from the cancelled job still own their addresses. If memory keeps running, their replies can fill a three-entry buffer and overflow it before the array takes another step.

[Open the offline viewer](../trace-reader.html#ingress) after extracting the project. Choose the reordered writes and change the limit from three to four. The bars show the space a successful run would need. The C++ executable stops at the first excess.

![Four replies accumulate before retirement resumes at clock 70](../examples/spill_arrivals.svg)

## Reproduce the boundary

From the project directory with a C++17 compiler, Make, Python 3.10+ and Node.js, run

```sh
make spill-arrivals-check
python3 -B - <<'PY'
from examples.spill_arrivals import workload, DEFAULT, simulate
args, opts = workload()
j = simulate(args, opts, DEFAULT, 4)
print(j['arrivals'][:4], max(j['backlog']), j['publication_clocks'], j['c'])
PY
```

The synthetic job multiplies a 2 × 4 matrix by a 4 × 4 matrix in two depth slices. A 44-byte budget leaves four pairs of partial sums to spill. A reset at local clock 26 cancels the first job. Its replacement negates the left operand and reuses the same addresses. The one-word trace ring has no waiting register and a 64-clock read delay. Local clock 32 remains pending throughout elapsed clocks 32–69.

| Request ID | Issue clock | Delay | Arrival | Waiting after arrival | Retirement |
|---:|---:|---:|---:|---:|---:|
| 1 | 17 | 40 | 57 | 1 | 70 |
| 3 | 21 | 38 | 59 | 2 | 71 |
| 0 | 15 | 48 | 63 | 3 | 72 |
| 2 | 19 | 44 | 64 | 4 | 73 |

The three-entry run fails at clock 64. With four entries, the replacement publishes after 131 elapsed clocks. The [fully paused model](COUPLED.md) takes 153. Both produce `[-96, 39, -54, -14, -54, 39, -96, 35]` in row-major order. The difference reflects the assumed memory clock behavior. It does not establish a hardware speedup.

## What counts as a waiting reply?

Pass `--return-buffer N` immediately before `--observe-data` on the [coupled executable](COUPLED.md#clock-contract-and-checks) to enable independent posted spill returns. Omit it to pause memory with the producer.

- On every elapsed clock the return lane admits at most one response, earliest due first. A request becomes due at its elapsed issue clock plus its assigned delay. Lower request ID wins ties. For ID 2 in the table, the deadline is 63 and ID 0 takes that edge. Four requests due at 63 therefore arrive on clocks 63–66.
- On enabled producer clocks the controller can retire one response, subject to its local grants. Reset permits arrival and suppresses retirement. Old stores retain their address fence through retirement. A cancelled read must drain even though its data is discarded. In the third viewer case, the old pair `[53, 5]` arrives at 81 and drains at 102. The replacement keeps `[-54, -14]`.
- JSON `arrivals` reports elapsed clock and ID. The existing `returns` rows record retirement in local time. `backlog` counts arrived responses after each elapsed edge up to publication. A reply consumed on arrival needs zero waiting entries. Simultaneous drain and refill use the same space.
- The allowed limit is 0–32. Invalid arguments exit with code 2. An overflow exits with code 3 and reports the first offending zero-based clock on stderr. Discard incomplete stdout. This limit checks capacity without changing issue policy.

## Evidence and limits

The [driver](../examples/spill_arrivals.py) pairs both clock models across three reset points, five delay patterns, three grant masks, five trace read latencies and two waiting-register settings. All 450 pairs agreed on the matrix across 124,102 elapsed clocks. There were 337 arrivals during producer holds in 100 independent runs. Publication came earlier in 178 pairs and tied in 272.

| Peak waiting entries | 0 | 1 | 2 | 3 | 4 |
|---|---:|---:|---:|---:|---:|
| Runs | 118 | 200 | 50 | 18 | 64 |

The [Python checker](../verify/spill_arrivals.py) reconstructs enabled clocks using the capture and reader checks. It sorts expected requests by deadline and ID, serializes arrivals and counts each response over the half-open interval from arrival to retirement. Every nonzero peak was challenged with one fewer entry in C++ (332 failures at the predicted edge). Every smaller legal limit equal to the peak reproduced the full trace. [Directed tests](../tests/test_spill_arrivals.py) also cover bypass, invalid limits, reset-edge arrival, tampered traces and 28 waiting responses with 32 outstanding slots.

The four-entry bound follows from retaining each of four request reservations until retirement. The model tracks arrived state inside those slots. It does not estimate extra SRAM or predict the minimum buffer for arbitrary hardware. Descriptor and panel traffic remain on producer time. The trace port is separate. No asynchronous crossing, RTL timing or physical measurements are modeled here.
