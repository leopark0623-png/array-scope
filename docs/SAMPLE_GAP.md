# Can a recorder lose a clock without changing a transfer?

[ArrayScope](../README.md) · [Offline experiment](../sample-gap.html) · [Python diagnostic](../verify/sample_gap.py)

During backpressure, a source can present the same word for many clocks. If a recorder misses one sample and doubles another, the length still looks right. Even the entire recorded interface can look right. How many extra bits per clock let us find both positions?

![Out of 16,256 pairs, 56 have unique positions without a marker, 14,850 with a toggle and all with a two-bit Gray code](../examples/sample_gap.svg)

The [example](../examples/sample_gap.py) uses the buffered read case from the [output register audit](STORAGE_AUDIT.md). Eight reads share the port with the accelerator. There are two slots, alternating delays of two and one clocks and a ready pulse every 16 clocks. The C++ probe samples valid, ready and a 32-bit word on all 128 edges. Ready is sampled directly because an idle edge with no transfer tells us nothing about readiness.

We drop one row and copy a **different** row next to itself, using original zero-based positions. Only the recording changes. Each row below counts all 128 × 127 ordered pairs. An invisible edit matches the clean trace. An ambiguous edit changes the trace but shares its result with another pair.

| Extra bits per row | Invisible | Ambiguous | Unique |
| --- | ---: | ---: | ---: |
| 0 | 1,628 | 14,572 | 56 |
| 1, toggle | 0 | 1,406 | 14,850 |
| 2, Gray code | 0 | 0 | 16,256 |

For three consecutive losses, [the marker can wrap](BURST_CAPTURE.md). Explore when an independent recorder count restores alignment.

## Try two counterexamples

Download the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip), extract it and open `sample-gap.html` beside its examples folder. The source column reveals the injected edit for teaching. The diagnostic sees only the sampled fields and a trusted reference.

1. Select **Inside a hold**. Word `0xa50000ff` stays valid with ready low on edges 2 through 14. Dropping 5 and repeating 10 leaves the unmarked trace intact. Toggle mode identifies a change but dropping 9 and repeating 4 fits equally well. Select Gray code to resolve the direction. All transfer times and values still match.
2. Select **Across a transfer**. Drop 5 and repeat 17. The first different transfer appears at recorded index 14. The Gray marker diverges at index 5, nine rows earlier. These are positions in an offline comparison, not a measurement of detection latency.

## Why two bits suffice

Generate the marker **before** the recorder and capture it with the word. Start at 00 and cycle through 01, 11, 10 and back to 00. Advance on idle, held and reader-reset edges. XOR of the bits supplies the toggle for comparison. Numbering rows after recording would hide the error.

Let the first and last differing indices be L and R. When the drop comes first, observed rows L through R must match the reference one row ahead. When the repeat comes first, they must match one row behind. Every Gray state differs from both neighbors and the two neighbors differ from each other. Thus every shifted row changes and the marker at L determines direction. The source pair (drop, repeat) is exactly (L, R+1) or (R, L−1), respectively.

On three identical payload samples any one-bit marking either has equal adjacent bits or alternates. Equal neighbors allow an invisible edit. In the alternating case ABA, dropping B and repeating either A gives AAA. Two bits are therefore minimal for a fixed-width per-row marker that works through arbitrary holds in this model. Gray coding changes only one bit per edge. Other sequences with three distinct consecutive states also work.

With weaker markers the [linear scan](../verify/sample_gap.py) checks **every** row between L and R in both directions. It extends each endpoint through adjacent equal rows. Each result block gives inclusive source ranges whose Cartesian product excludes equal positions. An unchanged sequence allows every distinct pair within each constant run, plus a clean capture. A single loss or repeat changes the length and uses matching prefix and suffix lengths instead. The scan takes linear time in the trace length, even when the number of possible pairs is quadratic.

## Reproduce

Use Make, a C++17 compiler, Python 3.10+ and Node.js 18+ from the project root. Choose an unused output directory.

```sh
make sample-gap-check
python3 -B examples/sample_gap.py --example build/gap --bits 2 --drop 5 --repeat 17
python3 -B -m verify.sample_gap build/gap/reference.csv build/gap/samples.csv
```

The last command intentionally exits 1. Expect `unique`, one pair (5, 17), first sample 5 and first transfer 14. Omit either edit to test a single error or both for a clean capture. Use `--bits 0` or `--bits 1` to compare. The [independent test](../tests/test_sample_gap.py) groups complete edited sequences by equality and compares every candidate set. It also checks all binary reference sequences of lengths 1–6 against every observation within one row of their length. The build compares the instrumented and ordinary C++ job outputs and checks the probe against the [AS2 ledger](PEER_AUDIT.md).

### Import a recording

Supply a matching full AS2 reference and a separate ASCII CSV with LF or CRLF endings, at most 1 MiB each. Use at most 8,193 observed rows. The exact header is `valid,ready,word`, optionally followed by `,toggle` or `,gray2`. Use canonical unsigned decimal fields, flags 0 or 1, a 32-bit word (zero when idle), and marker values 0–1 or 0–3. Resolve unknowns at the source. X and Z are rejected.

The JSON reports the number of possible edits (excluding clean), ranges, and up to three preceding rows at the first sample and transfer differences. Transfers compare accepted words by recorded index. Exit 0 means identical, even if hidden edits are possible. Exit 1 means unique, ambiguous or unexplained divergence. Exit 2 indicates invalid input.

A stale register in the [fault example](../peer-audit.html#refillFault) changes a word at 16 and a transfer at 31. No pair explains it. A fitting pair alone cannot establish cause. This diagnostic assumes a known starting phase, an intact synchronous marker and at most one drop and one repeat. It does not repair traces or cover arbitrary corruption, asynchronous capture or marker restarts. These results come from a synthetic software model. Hardware timing, area and RTL behavior remain unverified.
