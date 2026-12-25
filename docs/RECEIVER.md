# Ten writes between handshakes

[ArrayScope](../README.md) · [Interactive replay](../return-lane.html#receiver) · [C++ gate](../src/tagged_fetch.hpp) · [Independent checker](../verify/receiver.py)

A memory response can be valid for several clocks before the receiver accepts it. An early write may go unnoticed because the same data is presented again when the transfer completes. How often should a register monitor sample the write enable?

![Two groups of five early writes in the injected build. Both gates agree on the three accepted replies.](../examples/receiver.svg)

Open `return-lane.html` from the extracted ZIP and find **What happens between handshakes?** Select **Accepted replies only**. All ten differences disappear. Restore all clocks and compare clock 6 with clock 11. The upper row of writes comes from the production C++ gate. The lower row comes from a temporary build that writes whenever a live response is valid.

## Reproduce

Run from the ArrayScope directory with Make, C++17, Python 3.10+ and Node.js 18+. The three commands after the build compare saved captures. The last two should fail with exit code 2.

```sh
make receiver-check
python3 -B -m verify.receiver check examples/receiver-stimulus.txt examples/receiver-control.txt
python3 -B -m verify.receiver check examples/receiver-stimulus.txt examples/receiver-early.txt
python3 -B -m verify.receiver check examples/receiver-minimal.txt examples/receiver-minimal-early.txt
```

The [minimal input](../examples/receiver-minimal.txt) allocates tag 0 for the low word at clock 0. Its reply arrives at clock 1 with acceptance low. The [faulty capture](../examples/receiver-minimal-early.txt) reports a low-word write. The checker reports `clock 1 write expected 0 got 1`. A one-clock failure is impossible for this mutation because the receiver starts empty and a response requires a previously allocated tag. This shortest witness uses the isolated interface and allows a one-clock memory latency.

## What changed in the accelerator

The model now drives its configuration registers through the same two-tag receiver as the [standalone driver](../src/receiver.cpp). Each tag has three logical bits for occupancy, cancellation and word selection. A soft reset marks every occupied tag cancelled. The bit stays set across further resets until retirement. This avoids comparing an issuing job number with the current job number in the write path. The memory model still keeps job numbers for trace reporting.

For an explicit comparison, a straightforward design with separate busy and word bits plus the full generation number needs 9 generation bits for jobs 0 through 256, or 22 logical bits for two tags. The cancellation design uses six. It gives up the identity of the cancelled job and distributes reset to both entries. These are bookkeeping budgets under stated encodings. They exclude storage for data, the memory simulator, arbitration and request generation. No area, clock speed or synthesized register count is inferred.

## Check the experiment

The [generator](../examples/receiver.py) compiles a copy of the gate with its write condition changed from accepted and live to valid and live. It requires equality of the two complete accelerator JSON records, including the previous [accepted-reply probe](SHADOW.md). It then replays the same input through both receiver builds, observing every clock.

| Zero-based clock | Event | Control | Injected gate |
|---|---|---|---|
| 0–2 | Allocate tag 0, cancel twice | Hold | Hold |
| 3–5 | New request on tag 1, old response retires at 5 | Hold | Hold |
| 6–10 | Reuse tag 0 at 6 while tag 1 waits | Hold | Five low writes |
| 11 | Accept tag 1 | Low write | Low write |
| 12–16 | Tag 0 waits | Hold | Five high writes |
| 17 | Accept tag 0 | High write | High write |
| 18–33 | Install, compute and publish [13, 16] | Hold | Hold |

The control and fault agree on all three accepted replies. Across the entire 34-clock run, the control writes twice and the injected gate writes twelve times. This is a protocol violation in a synthetic fault model. It does not demonstrate a wrong matrix or a defect in a physical device.

## Interface and capture timing

Each file contains decimal integers separated by spaces, one row per clock, starting at zero. No header or gaps. A fresh run starts empty.

| File | Fields |
|---|---|
| [Stimulus](../examples/receiver-stimulus.txt) | `clock reset request_tag word send reply_tag take` |
| [Control](../examples/receiver-control.txt) or [fault](../examples/receiver-early.txt) | `clock busy killed upper write` |

A tag is 0 or 1 when valid and −1 when absent. Word 0 precedes word 1. Set word to zero without a request. Send and take indicate actual transfers. A stalled source holds its offer until transfer or reset. Reset suppresses both offers and both transfers. A pending response remains owed across reset. A new request may coincide with a reply on a different tag. Allocation uses the pre-edge free set.

Sample the two-bit write mask **before** the rising edge. Values 0, 1 and 2 mean hold, low and high. Sample the other three masks **after** the edge, with bit i referring to tag i. Unoccupied tags have zero metadata. The driver expects legal source behavior. The Python checker validates source order, hold rules and the observed state, rejecting unknown values and missing or extra rows.

Export another verified tagged capture with its independently supplied plan. Use a fresh output path.

```sh
python3 -B -m verify.receiver export examples/shadow-control.json examples/shadow-plan.json --slots 2 build/pins.txt
build/receiver < build/pins.txt > build/samples.txt
python3 -B -m verify.receiver check build/pins.txt build/samples.txt
```

Export derives input pins from bus events. It cannot recover unsampled internal writes. The separate receiver replay produces the observations. Clocks outside tagged setup become idle inputs except for reset.

## Coverage and limits

The Python ledger records the generation and word of each accepted request. A breadth-first search merges histories when the live tags, cancellation status, word positions, issued count and stalled offers agree. A previous job can never become current again. Each reachable state has a shortest prefix, followed in turn by each legal input. The [tests](../tests/test_receiver.py) also try all 144 raw encodings per state to cross-check the legal input generator.

- **105 reachable states, 540 legal transitions** under this contract, including the source constraints. The control matches all of them. The mutation changes the write mask on 52 of the final transitions. These counts describe a finite control graph, not a failure probability.
- **1,024 mixed-shape runs, 643,154 clocks** with `make receiver-sweep`. One tag with delays 11 and 3 covers 344,182 clocks. Two tags with delays 3 and 11 cover 298,972. Seeds and spill schedules differ, so this is a correctness exercise.

The graph excludes payload values, timing guarantees, memory arbitration and invalid sources. The full C++ regression separately checks scheduling and matrix arithmetic. The viewer replays recorded samples. External HDL simulation, synthesis and physical measurement remain open.
