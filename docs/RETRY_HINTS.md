# Earlier detection of a missing retry

A reset interrupts an accepted byte sequence. How long should a monitor wait before reporting a silent output? Waiting through the worst possible arbitration delay wastes time when the peer has already finished. Trusting an incorrect observation can flag a healthy system. This experiment measures both effects.

![Mean and worst-case delays in 528 short-burst simulations](../examples/retry_hints.svg)

## Run the experiment

Extract the repository and open [the interactive replay](../retry-hints.html) locally. Switch traffic profiles to see where each observation helps. In the second panel, keep the two low bits flipped and change from three to five bits. Flip additional bits to see where protection ends. The panel uses stored replays of all 40 masks across both widths.

Rebuild from the project directory with Make, C++17, Python 3.10+ and Node.js 18+.

```sh
make hint-check
python3 -B examples/retry_hints.py --profile short --resets 75 88
python3 -B examples/retry_hints.py --profile short --resets 11 12 --width 3 --xor 3
python3 -B examples/retry_hints.py --profile short --resets 11 12 --width 5 --xor 3
```

Use one to three increasing resets within a single interrupted transfer. The first must interrupt a partial word. The others must arrive no later than the next retry offer. The four `alarms` entries give absolute clocks for injected silence with sink only, peer completion only, direct issue only and both flags. The separate `clean_replay` applies the XOR mask to the final symbol while leaving all sink data intact.

## Two observations at the end of the reset edge

The [instrumented build](../src/coupled.hpp) adds one raw value per observed reader reset. The default build keeps its original format. The [reader](../src/trace_port.hpp) samples **after** same-edge responses, cancellations and request grants. Killed requests still own tags until their replies arrive.

- **Direct issue (bit 1)** requires a spare tag and no queued physical request. The interrupted word is still resident. Eager recovery can issue it on the next clock with no request ahead. A returned tag becomes reusable on that next clock. A spare tag by itself cannot rule out a stalled predecessor.
- **Peer retired (bit 0)** means all peer responses have won the port. A stalled peer sink can still hold local data, but this finite peer cannot request further service. A round-robin trace client can use every open slot. Fixed arbitration still spends alternating slots on the peer.

Start with the [sink-only bound](VISIBILITY.md). Count two open slots per required grant, reduced to one for a retired peer under round-robin. With direct issue, skip the stale-tag wait and budget one request grant. Otherwise keep the original tag wait and two request grants. After retry latency, always allow two response grants because an older transaction can still lead. Add one clock for the registered offer. An offer exactly at the deadline succeeds. A new reset there renews the obligation.

For resets 75 and 88 under short traffic, a stale response frees a tag at 88. Both flags are set. A request grant at 89 plus seven clocks gives 96. Two response opportunities at 96 and 104 give an inclusive deadline of **105**. The healthy trace offers byte zero there. With output removed, the monitor now times out at 105 instead of 153.

## What was compared

The [sweep](../examples/retry_hints.py) selects every partial-word reset position on the independent reset-free byte stream. It includes that reset alone and each possible second reset from the next clock through the first retry offer, inclusive. Each profile has 32 initial positions. Longer waits admit more pairs, so means are per schedule within each profile. These synthetic inputs do not estimate real traffic frequencies.

All profiles use eight trace words, two tags, four little-endian beats, ready mask `1011`, and drop-on-reset recovery. Short and busy have a request opportunity every clock and a response opportunity every eight clocks. They use two and sixteen peer reads respectively, with different peer windows and readiness. Sparse requests open at phase four of five and replies at phase zero of five, with initial/retry delays 11/1. Fixed turns use replies every five clocks. Other profiles use delays 3/7. See `PROFILES` for all parameters.

The C++ run is checked against the Python service ledger and independently predicted bytes. Issue, grant and return counts independently reconstruct the flags. Every single-reset run is also compared with an uninstrumented binary. At the last reset the test copies each monitor and feeds idle beats until timeout. The original monitor continues on the clean trace.

| Profile | Runs | Sink only | Peer only | Direct only | Both | Earlier alarms | Worst, sink → both |
|---|---:|---:|---:|---:|---:|---:|---:|
| short | 528 | 60.09 | 39.52 | 49.97 | 32.36 | 468 | 65 → 65 |
| busy | 880 | 60.65 | 60.65 | 54.58 | 54.58 | 228 | 65 → 65 |
| queued | 226 | 56.64 | 28.05 | 38.03 | 17.52 | 226 | 62 → 32 |
| fixed | 576 | 45.87 | 45.87 | 38.30 | 38.30 | 227 | 49 → 49 |

The four mean columns measure clocks from the last reset until a missing offer is reported. No intact sample caused a false alarm in 2,210 runs. All 8,840 silence replays timed out at the assigned edge. In short traffic the mean fell 46.1% while the worst case stayed at 65 clocks. This improves detection latency only. It does not accelerate matrix multiplication.

## When an observation lies

The [decoder](../verify/retry_hints.py) assumes aligned reset samples. Unavailable observations, invalid symbols and a peer completion that reverses an earlier completion fall back to the sink-only deadline for that reset. Off-reset samples raise an input error.

| Raw flags | Parity, 3 bits | Minimum distance 3, 5 bits |
|---|---|---|
| 00 | 000 | 00000 |
| 01 | 011 | 10011 |
| 10 | 101 | 11100 |
| 11 | 110 | 01111 |

The five-bit code costs two more bits per reset than parity. The [tests](../tests/test_retry_hints.py) enumerate all four inputs and every mask. The decoder rejects any one-bit error in the parity code and any one- or two-bit error in the five-bit code. It discards invalid samples without correcting them. These costs exclude framing, capture logic and transport.

At resets 11 and 12 the clean offer comes at 41. The true final flags are 10. XOR 3 changes 101 to 110, falsely declaring the peer retired. The parity monitor times out at 33. With five bits the damaged 11111 is invalid and the deadline reverts to 73. XOR 19 changes three bits and maps 11100 to a valid 01111, recreating the false alarm. Neither encoding guarantees protection against misaligned samples or a faulty source producing a valid symbol.

The optional probe runs in C++. Encoding, corruption and silence injection run in software. No RTL timing, synthesized area or device measurements are implied.
