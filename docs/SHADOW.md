# A cancelled reply can still write a register

[ArrayScope](../README.md) · [Inspector](../return-lane.html#shadow) · [Setup plan](../examples/shadow-plan.json) · [Control](../examples/shadow-control.json) · [Injected fault](../examples/shadow-fault.json)

A reset can cancel a job while memory still owes it a response. The receiver must accept that response to free the tag. Should it also update the configuration for the next multiply?

![Clock 4 releases tag 0. Only the faulty model writes the word. Clock 5 reuses the tag.](../examples/shadow.svg)

Both C++ runs publish **[13, 16] at clock 23**. To see why the trace can hide a mistake, open `return-lane.html` from the extracted ZIP. In the panel about a returned word belonging to the wrong job, turn off **Show write enables**, inspect **Old reply**, then turn the enables back on. Step to clock 6 to see the overwriting transfer.

## Reproduce

Use C++17, Make, Python 3 and Node.js from the project directory. The first command checks the fixtures, compiles a temporary faulty model, runs the paired experiment and checks the offline display. The two replay commands use only Python and the saved JSON.

```sh
make shadow-check
python3 -B -m verify.diagnose examples/shadow-control.json --slots 2 --signals both --plan examples/shadow-plan.json --require-shadow
# Expected failure, exit 2
python3 -B -m verify.diagnose examples/shadow-fault.json --slots 2 --signals both --plan examples/shadow-plan.json --require-shadow
```

The first mismatch reads `clock 4 tag 0 owner 0 active 1 shadow enable 1 expected 0`. Here active means the job requesting setup. The array installs its layout later.

## Why values alone fail

The two jobs use opposite signs for both input matrices. Multiplication cancels the signs. Both jobs also load the same two 8-byte words, [rows, inner] = [1, 3] and [columns, pass depth] = [2, 2]. A partial configuration lives in temporary registers until the install edge. Memory accepts every request and has separate four-clock and two-clock delays for the two words.

| Clock | Event | Required action |
|---:|---|---|
| 0 | Job 0 requests word 0 on tag 0 | Remember the issuing job |
| 1 | Reset | Abandon eight requested bytes, keep the tag busy |
| 2 | Job 1 requests word 0 on tag 1 | Leave tag 0 reserved |
| 4 | Job 0 returns word 0 | Retire tag 0 with write disabled |
| 5 | Job 1 requests word 1 on tag 0 | Reuse the released tag |
| 6, 7 | Both current words return | Enable both writes |
| 8 | Install job 1 | Select its 22-byte layout |

The [temporary mutation](../examples/wide_mutation.py) forces the actual write gate high on every accepted reply. It leaves accounting and tag retirement alone. Even a correct stale count cannot certify the gate. The live transfer at clock 6 overwrites the faulty write before installation.

## Check a new capture

Supply the [job plan](HANDOFF.md) independently. For a guarded descriptor run, call `verify.handoff.make_plan(args, opts)` before launching `verify.split_k.run(*args, **opts, observe=True)`. The plan includes read and reply masks, delay indexing, tag or blocking fetch configuration, issue policy and optional shared setup port. See the [driver](../examples/shadow.py).

The [audit](../verify/descriptor.py) reconstructs owners from resets and accepted requests, checks stalled offers, retirement order, spill priority and the installed layout. Allocation uses the free set at the start of each clock. The [probe checker](../verify/shadow.py) then compares the expected enable against each recorded sample. For tagged setup, C++ `--observe` appends one `[clock, enable]` per accepted reply, in order. This costs one additional logical bit per transfer plus clock and serialization overhead. Neither the default trace nor `--observe-reset` records this gate. A missing stream is reported as `unobserved` unless required. A malformed or inconsistent stream always fails.

## Synthetic results

[The sweep](../examples/shadow.py) covers one and two tags, each word latency from 1 through 4, and three read/reply mask pairs. For each of the 96 configurations it moves a single reset from clock zero through the first uninterrupted install edge, inclusive.

| Paired runs | All previous trace fields identical | New probe rejected fault |
|---|---:|---:|
| 604 with stale replies | 604 | 604 |
| 296 without a stale reply | 296 | 0 |

The 604 affected runs contain 684 stale transfers. The checker stops at the first inconsistent sample in each run. The other 296 never exercise the injected error. Identical behavior on those inputs gives no evidence about how a stale transfer would be handled.

Run `make shadow-sweep` for an additional mixed-shape regression with consecutive resets, both restart policies and a separate Python schedule and arithmetic reference.

| Setup | Runs | Simulated clocks | Aborted descriptor bytes |
|---|---:|---:|---:|
| Immediate | 512 | 285,046 | 760 |
| Blocking, five clocks | 512 | 293,083 | 2,752 |
| Two tags, delays 3 and 11, logical spill delays | 512 | 298,972 | 3,728 |

These workloads exercise correctness. They vary delay indexing and interruption points, so the totals cannot rank performance. The probe checks the enable on accepted tagged responses only. It cannot certify every register value, detect arbitrary writes on idle edges or prove the probe itself faithful. The [receiver replay](RECEIVER.md) checks the write mask on every edge. Exact panel timing is compared in generated runs. The offline display replays the saved example. There is no RTL, synthesis or hardware measurement in these results.
