# When the write is right and the value is wrong

[Try the offline experiment](../payload.html) · [Read the C++ receiver](../src/tagged_fetch.hpp) · [Inspect the independent check](../verify/payload.py)

A cancelled job can conceal a data error. Both builds accept the same responses, assert the same write enables and publish the same four numbers. One temporarily stores the wrong row count. This experiment separates two questions. Can we see that short-lived error? Can we choose a small set of jobs that makes permanent routing errors easier to diagnose?

## Catch a bad write before reset

Run from the project directory with a C++17 compiler, Make, Python 3.10+ and Node.js.

```sh
make payload-check
python3 -m verify.diagnose examples/payload-control.json --slots 2 --signals both --plan examples/payload-plan.json --require-data
python3 -m verify.diagnose examples/payload-reversed.json --slots 2 --signals both --plan examples/payload-plan.json --require-data
```

The last command should fail with exit 2 and `clock 9 job 1 pending.M expected 3 got 5`. [The driver](../examples/payload.py) compiles a temporary C++ variant that reverses the two fields in each accepted word. The two surviving installations have identical fields within each word, so reversing the lanes has no visible effect there.

| Clock | Event | Why the error is easy to miss |
|---:|---|---|
| 6 | Install job 0 | All four fields equal 2. |
| 7 | Reset | Job 1 requests M=3, K=5, N=2, D=1. |
| 9 | Accept the low word | The variant stages 5,3 instead of 3,5. Only this sample differs. |
| 10 | Reset | Job 1 never installs. |
| 13 | Retire an obsolete response | It cannot update the new job. |
| 18 | Install job 2 | All four fields again equal 2. |
| 29 | Publish job 2 | Both report `[92,-51,1,12]`. |

The driver checks that removing the new samples makes the entire two traces equal. Checking the output alone would also miss this failure.

## Read the samples

Use `observe='data'` in [the Python runner](../verify/split_k.py) or put `--observe-data` last on the C++ command line for tagged, guarded descriptor reshapes. This includes the [write-enable probe](RECEIVER.md). Older captures without data remain readable and report data as unobserved. Use `--require-data` to reject them.

Each row of `descriptor_state` contains twelve integers, sampled after a setup edge (G), reset (X) or installation (I).

```text
clock generation valid pending.M pending.K pending.N pending.D selected active.M active.K active.N active.D
```

Clock and job numbering start at zero. The low valid bit covers M and K, the next bit covers N and pass depth D. Reset advances the generation and invalidates the pending record. Invalid fields read as zero in the trace. This convention says nothing about physical register clearing. The last installed layout remains visible across reset, idle until replaced. Before the first installation, selected is −1 and the active fields read as zero.

The checker derives the required dimensions from the operand matrices and depth in the job plan. It uses a separate [transaction ledger](../verify/receiver.py) to decide when each word should be present. This avoids using a returned word as its own expected value. Reset sampling occurs on the reset edge itself, including consecutive resets during a panel drain. These samples do not monitor every internal register during arithmetic.

## Choose six jobs

For an M×K by K×N product, M and N range from 1 to 16, K from 1 to 4096 and D from 1 to min(K,128). The four 32-bit fields therefore have 5 + 13 + 5 + 8 = 31 variable bit positions. The remaining 97 upper bits stay zero for legal jobs and are outside this experiment.

Read one bit down a column of six jobs to get its signature. To catch both constant faults, every signature must contain both values. To expose a swap, every pair must differ. Five jobs give only 2⁵ − 2 = 30 nonconstant signatures. Six are sufficient because [these legal configurations](../examples/payload-installed.json) realize 31 distinct nonconstant signatures.

| Job | M | K | N | D |
|---:|---:|---:|---:|---:|
| 1 | 16 | 760 | 3 | 95 |
| 2 | 1 | 4096 | 8 | 126 |
| 3 | 8 | 695 | 16 | 45 |
| 4 | 10 | 1925 | 3 | 128 |
| 5 | 7 | 870 | 13 | 25 |
| 6 | 1 | 3581 | 4 | 76 |

![Swapping M4 and D7 is invisible when both columns peak on job 6. The chosen jobs separate their peaks.](../examples/payload.svg)

Sorting each field independently preserves the six values of each field but creates 17 indistinguishable pairs. For example, M bit 4 and D bit 7 both read `000001` in job order. The proposed pairing gives `100000` and `000100`. Each indistinguishable pair hides two directed copies and one swap.

## Reproduce the comparison

```sh
make payload-sweep
python3 -m verify.wiring examples/payload-installed.json
python3 -m verify.wiring examples/payload-swap.json
```

The first capture prints `match` (exit 0). The edited capture prints `swap M4 D7` (exit 1). Malformed input exits 2. A copy lists the destination first. [The decoder](../verify/wiring.py) treats a changed signature as a constant or a copy of a known source, and two exchanged signatures as a swap. Other discrepancies can return `unclassified`.

The driver executes 18 complete synthetic products in C++ with two slots, a budget of 65,536 and `--tags 2 4 1` so the high word arrives first. Python checks timing and arithmetic, then edits the captured installed fields for each single persistent fault. There are 62 stuck values, 31 × 30 directed copies and 31 × 30 / 2 swaps. The table counts detectable changes. For the last row the test also requires the exact fault identity each time.

| Six jobs | Stuck | Copy | Swap | Total detected | Full model clocks |
|---|---:|---:|---:|---:|---:|
| M=K=N=D in 1,2,3,4,8,16 | 51 | 760 | 380 | 1,191 | 576 |
| Each field sorted | 62 | 896 | 448 | 1,406 | 53,715 |
| Distinct signatures | 62 | 930 | 465 | 1,457 | 33,181 |

These runs perform different amounts of arithmetic. The minimum applies to job count under this fault model, with no claim of minimum cycles.

### Check installation only

```sh
python3 examples/payload.py --scan > build/installed.json
cmp build/installed.json examples/payload-installed.json
python3 -m verify.wiring build/installed.json
```

With grants open and the same tag settings, the model repeats `GGGGGIX` six times. Installations at clocks 5, 12, 19, 26, 33 and 40 are cancelled on the next edge before panel reads. A final 1×1 job publishes (−8) × (−9) = 72 at clock 53. These 54 model clocks recover the same six records, skipping the six matrix results. Use the full runs to verify arithmetic.

**Limits.** The lane reversal runs in compiled software. The 1,457 wiring cases are edits to captured bits after execution. They do not exercise a faulty downstream datapath. Multiple or intermittent faults can mimic a single fault. Diagnosis assumes complete, correctly ordered observations. No external HDL simulation, synthesis or physical measurements enter these results.
