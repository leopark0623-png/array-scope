# When fifteen records tell the wrong story

[Inject a fault](../latency-order.html#integrity) · [Clean sampler](RETRY_CAPTURE.md) · [ArrayScope](../README.md)

At delay 41 and phase 9, registered feedback never produces an earlier response. In the direct recording, duplicate events 1–4 and lose events 5–8. A count check still sees 15. The sampled clocks now match a clean case at delay 42, phase 33. The decoder confidently reports grant **5**.

Open `latency-order.html` locally and select **Inject a fault**. Leave **Replay 4** selected. Switch from **counter** to **square-free**. The timestamps stay the same. Only the latter tag pattern exposes the replay. Try **Swap** to see a failure outside the guarantee.

## Where the error happens

The [C++ driver](../tests/retry_integrity.cpp) runs the [same signed matrix workload](../tests/retry_pair.hpp) twice, once for each slot feedback policy. After two cancellations, the source tags each live acceptance before any recorder fault. It sends the clock residue and tag together. The accelerator never waits for this debug stream. Every run checks the output matrix. Full clocks determine the first earlier grant independently of the recorder.

One passive channel drops one contiguous block of length *k* and immediately duplicates another disjoint block of the same length, in either order. The duplicate retains its original tags. Only one run of a pair is damaged. Each [receiver](../tests/retry_integrity.hpp) compares **every** incoming tag against its local slot, even when that timestamp will be discarded. A mismatch sets an error flag that stays high until a new frame. Ending early or receiving a sixteenth event also invalidates the frame.

## Why the pattern works

For a four-event shift the repeating counter reads `0123 0123` before and after the copy. In contrast the first eight scheduled tags read `0102 0120`. Copying the first four produces `0102 0102`, so the receiver detects a mismatch in slot 7.

The full schedule `010201202101201` is **square-free**. It has no adjacent equal blocks of any positive length. A replay puts two identical tag blocks next to each other. Dropping a disjoint block leaves both copies intact. Therefore the resulting tag stream cannot equal the expected schedule. This argument does not depend on the clock residues.

Three symbols suffice and two cannot cover all these placements using only slot-by-slot tag comparison. To avoid equal adjacent symbols a binary schedule must alternate, which repeats a length-two block after four slots. Replaying the first two and removing the next two then passes. The [Python checker](../examples/retry_integrity_scan.py) builds the first valid ternary schedule by rejecting each prefix that ends in a repeated block.

## Measured in the simulator

The 2,560 pairs cover slow delays 25–64 and phases 0–63 with all other delays 24 and READY high. Each source feeds parallel recorder experiments. There are 5,120 C++ runs and 616 fault placements per run. For each length, two disjoint ordered intervals fit in 15 slots in (16 − 2*k*)(17 − 2*k*) ways. The verifier edits lists of event identities and compares every C++ payload and decision against those predictions and the saved clock residues.

| Block length | Injections | Wrong lookups without tags | Rejected by toggle | Rejected by mod 4 | Rejected by square-free |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 1,075,200 | 16,089 | 1,075,200 | 1,075,200 | 1,075,200 |
| 2 | 798,720 | 6 | 0 | 798,720 | 798,720 |
| 3 | 563,200 | 19,589 | 563,200 | 563,200 | 563,200 |
| 4 | 368,640 | 108 | 0 | 0 | 368,640 |
| 5 | 215,040 | 34 | 215,040 | 215,040 | 215,040 |
| 6 | 102,400 | 95 | 0 | 102,400 | 102,400 |
| 7 | 30,720 | 27 | 30,720 | 30,720 | 30,720 |
| **Total** | **3,153,920** | **35,948** | **1,884,160** | **2,785,280** | **3,153,920** |

A wrong lookup returns a known label different from the full-clock answer. Unknown words, unchanged samples and changed words with the right label count separately. All 2,560 clean pairs passed. The square-free guard rejected every injected block fault, including those with unchanged samples. It does not repair data. These counts describe an exhaustive fault set for this fixture and say nothing about real fault rates.

## Reproduce

Use a C++17 compiler, Make, Python 3.9+ and Node.js 18+. Run from the project root.

```sh
make retry-capture-check
make retry-integrity-check
python3 -B examples/retry_integrity_scan.py --decode 00001011100011001011111011110001001100100100111011101011110001
python3 -B examples/retry_integrity_scan.py --decode 10001011100011001011111011110001001100100100111011101011110001
```

The first target regenerates the clean traces in memory and checks the embedded catalog. The second runs the fault sweep, [negative and boundary tests](../tests/test_retry_integrity.py) and a mock DOM replay. The two commands below the targets reproduce the opening example. With both flags clear the decoder returns 5. With a direct error it returns `reject` and no candidates. A label of 0 means no earlier response.

The host frame has two error flags (direct then registered), followed by two 30-bit payloads. Each payload contains the low six bits at slots 1, 2, 5, 7 and 14. Retained data increases from 60 to 62 bits per pair. The two-bit tag travels on **each** event, adding 60 internal tag bits over the pair. A counter and this schedule have equal tag width. Their logic costs can differ. Both ends need aligned positions and the schedule needs a mapping from position to symbol. No area, timing or power has been measured.

## A failure worth keeping

Swap direct observations 11 and 14 at delay 25, phase 0. Both carry tag 0. The recorded answer changes from none to grant 8 with no tag error. This counterexample uses the saved observations. Other exclusions include modified timestamps, corrupted flags, errors before tagging, frame misalignment and multiple independent edits. The experiment models record order without physical transport timing or RTL simulation.
