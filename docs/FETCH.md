# When a slower reply helps

[ArrayScope](../README.md) · [Project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip) · [Replay source](../examples/fetch.py) · [Boundary tests](../tests/test_fetch.py)

A cancelled job still has a partial sum travelling to memory. Can the next matrix start loading its configuration while that write completes? In this synthetic example, a 17-clock deadline holds for write latencies of **5 and 7** clocks. It fails at **6**.

![Recovery times for two policies across the first sixteen write delays](../examples/fetch.svg)

## Reproduce the collision

Run these commands from the extracted project directory with Make, a C++17 compiler and Python 3.

```sh
make fetch-check
python3 -B examples/fetch.py --delay 6
python3 -B examples/fetch.py --delay 7
```

The original job multiplies [2, 3] by rows [5, 6] and [7, 8] at pass depth one. It posts [10, 12] at clock 16. Reset at 17 selects a one-element product, −128 × 127. Each descriptor request takes four clocks to return. The controller can either wait for the old write before requesting the first beat (drain), or start at 18 (overlap). Both paths publish −16,256.

| Write delay | Write receipt | First configuration receipt, overlap | Publication clock, overlap | Recovery, overlap | Recovery, drain |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 5 | 21 | 22 | 34 | 17 | 21 |
| 6 | 22 | 23 | 35 | 18 | 22 |
| 7 | 23 | 22 | 34 | 17 | 23 |

At clock 22 the six-clock write wins the only response slot. The configuration payload stays valid until 23. At latency seven, the configuration crosses first and the write completes while the next request issues. A second collision occurs at latency eleven, when the second beat would return at 27.

The test compiles a temporary C++ variant that allows both responses on a tie. The faulty build reports success at 34 and produces the right number. The [protocol checker](../verify/descriptor.py) rejects clock 22. A final-value comparison alone would certify a deadline that the legal controller misses.

## Bus contract

Append `--fetch 4` after [`--descriptor`](DESCRIPTOR.md) to separate requests and responses. The delay is an integer from 1 to 64. Omitting the option retains same-edge delivery. For a direct replay of the middle row, run the following after building.

```sh
echo '1 2 2 1 20 1 1 1 17 1 2 3 5 6 7 8 1 1 1 1 -128 127' | build/split-k --posted address 2 6,1 1 --reshape overlap 1 --descriptor --fetch 4
```

* An accepted L request occupies one external 8-byte slot. The payload fields on L are zero. U indicates a live wait and O a cancelled wait. Both carry the original generation, byte offset, size, acceptance bit and two payload fields. The payload appears at the due clock and stays stable until accepted. Before that clock both fields are zero.
* Reset takes precedence over every handshake. It invalidates the shadow layout but preserves the outstanding request across further resets. O retires that request without installing data. A new L may issue on the following clock. For example, 256 resets at clocks 1 through 256, a delay of 64 and service every 32 clocks leave generation 0 in the slot until clock 288. Generation 256 first issues at 289.
* Panel requests cannot overlap setup. The descriptor shares the posted response mask even without a panel queue. At each enabled edge a due spill takes priority. The descriptor can wait behind only a finite set of old spills because setup creates no new ones. Panel versus spill arbitration remains unchanged outside setup.
* The one-slot path requires no out-of-order buffer. It must wait even when the cancelled reply is far away. The extra payload slot is outside matrix scratch. `stale_fetch` counts discarded responses, while `aborted_bytes` includes accepted configuration requests whose layout never activated, including data already returned.

## Checking a deadline

The Python [calendar](../verify/split_k.py) books enabled dates after removing spill receipts and clips each wait at the next reset. The separate trace checker tracks requests and due dates from accepted events. Both compare against C++ executions. The [recovery budgets](../verify/restart_bound.py) use no future trace data.

The coarse budget adds three response waits for one possible cancelled beat and two new beats. Each costs at most the delay plus the largest service gap minus one, with competing spill work charged separately. For the phase bound, set `descriptor=True, fetch=4` and set `overlap=True` only for the overlap controller. The prefix ends at reset. No further reset is assumed.

With no old panel in flight, reserve every outstanding spill's earliest enabled return in due order. These slots cannot be taken by configuration. Skip those dates for any cancelled beat and both fresh beats. For a direct single pass the old spills only have to finish before publication. Otherwise the bound conservatively waits for residual work before loading the first panel. Drain mode and mixed panel histories use the serialized bound. See the [baseline timing argument](DEADLINE.md) for the remaining costs.

## Evidence and limits

The replay checks every delay from 1 to 64 under both policies. In this example all 128 phase bounds match the C++ times and an independent hand count. The old receipt clock is the larger of 18 and 16 plus the delay. Overlap takes 17 clocks plus one on either collision, or longer if publication must wait until the clock after the old receipt.

```sh
python3 -B examples/deadline.py --sweep --descriptor --fetch 2
python3 -B examples/reshape_stress.py --seed 113 --descriptor --fetch 4
python3 -B examples/reshape_stress.py --seed 114 --descriptor --fetch 1
```

The sweep checks 7,776 cases including 1,944 mixed drains. The original calibration printed first is preloaded. Both budgets covered all sweep and randomized cases.

| Seed | Runs | Simulated clocks | Discarded replies | Spill wins against ready data | Exact phase bounds |
| --- | ---: | ---: | ---: | ---: | ---: |
| 113 | 2,048 | 1,371,710 | 753 | 32 | 188 |
| 114 | 2,048 | 1,492,461 | 346 | 116 | 228 |

A single outstanding request, fixed fetch latency and periodic service limit the scope. This experiment uses software traces and synthetic inputs. The [two-tag experiment](TAGGED.md) allows concurrent reads. Physical area, RTL equivalence and measured throughput remain open.
