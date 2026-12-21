# When eight lanes ask for the same bank

[ArrayScope](../README.md) · [Offline explorer](../lanes.html) · [All 12 measurements from the model](../examples/lanes.csv)

An 8 × 8 mesh can need eight A bytes and eight B bytes on the same clock. Splitting each operand into eight banks gives enough aggregate bandwidth. Whether it delivers those bytes together depends on the addresses.

## Follow one step

Open `lanes.html` after extracting the ZIP. Leave the first job at step 7. Each row represents a clock, and each column is one physical bank. Read the signed samples below the lane names.

* **Plain layout.** At row lane i the reduction coordinate is 7 − i. With K = 9 the packed A address is 9i + 7 − i = 7 + 8i. All eight reads go to bank 7. A0 wins at clock 103. A7 arrives at clock 110. The mesh advances once.
* **Rotate A.** Shift the bank assignment by one per eight-byte word. The same eight addresses now select banks 7, 0, 1, 2, 3, 4, 5, 6. All lanes arrive at clock 82. Earlier steps also took fewer clocks.
* **Rotate B too.** The B offsets are 56, 49, 42, 35, 28, 21, 14, 7. They already use eight distinct banks. Adding the word index sends every one to bank 7. The bottleneck switches sides.

## Whole-job comparison

All numbers are simulated. Each cell gives **job clocks / bank stall clocks**. Within each row only the bank mapping changes. The rightmost tile of the last job has width 5, so the B address stride changes from −7 to −4.

| M × K × N | Plain | Rotate A | Rotate A and B | Rotate B | Input payload capacity |
|---|---:|---:|---:|---:|---:|
| 24 × 9 × 24 | 2,136 / 504 | 1,633 / 0 | 2,136 / 504 | 2,136 / 504 | 180 B |
| 24 × 16 × 24 | 1,984 / 0 | 2,046 / 63 | 2,925 / 945 | 2,925 / 945 | 292 B |
| 24 × 9 × 21 | 1,952 / 504 | 1,492 / 42 | 1,783 / 336 | 1,952 / 504 | 180 B |

For K = 9 and N = 24, rotating A saves **503 clocks (23.55%)**. The job still transfers 720 input and 2,304 output bytes. Both mappings perform 1,296 local operand reads and advance the mesh 207 times. The external port keeps its position in a periodic ready mask while the mesh waits. Two extra bytes arrive early in the rotated run. Demand load time falls from 235 to 234 clocks and stores rise from 1,190 to 1,192. That accounts for the one-clock difference between bank stalls removed and total clocks saved.

For K = 16 the A stride is 15. It already visits every bank. At step 8, rotating A maps offsets 8 and 23 to bank 1 and introduces a wait. A fixed rotation can hurt even with the same mesh, port width and service calendar.

## Reproduce

Run from the project root with C++17, Python 3 and Node.js.

```sh
make all
python3 -B examples/lane_study.py --check
python3 -B -m unittest discover -s tests -p test_banking.py -v
node tests/lanes.cjs
```

For a single run, change either skew below to 1 to rotate the corresponding operand. The masks close read slots 1 and 56 and write slots 16 and 19 of every 62 clocks, counting from zero. Add `--trace 1 --inspect 1 --tap 1` for every port event, cell sample and boundary token.

```sh
R=$(python3 -c "print(''.join('0' if i in (1,56) else '1' for i in range(62)))")
W=$(python3 -c "print(''.join('0' if i in (16,19) else '1' for i in range(62)))")
build/arrayscope --resume 1 --order snake --cache 2 --size 8 --bandwidth 2 \
  --recycle 1 --stage 20 --copy-width 2 --copy-order idle --banks 8 \
  --skew-a 0 --skew-b 0 --read-ready "$R" --write-ready "$W" \
  < examples/scale-24x9x24.txt
```

## Timing and storage contract

* Use [explicit copying](COPY.md) in the two-slot snake configuration. The fixed-stage baseline (`--recycle 0`) also supports banking. Omitting `--banks` preserves the previous unrestricted lane reads.
* Let D be the mesh side and F the number of banks **per operand** (1–16). For local byte x, the word is floor(x/F) and the bank is (x + word × skew) modulo F. Each skew defaults to zero and must be in [0, F). Within a word this permutes the byte positions, so the pair (bank, word) uniquely identifies the byte.
* A packs rows with stride K. B packs rows with the current tile width. At step s, lane i requests reduction coordinate s − i when in range. Each bank accepts one access per clock. The lowest pending lane wins, and each completed byte waits in a latch. By default the final grant and injection share a clock. [Registered responses](RESPONSES.md) separate request and consumption. A step without any inputs still advances the mesh to flush the pipeline.
* A partially gathered step emits a stall. PE registers hold, the boundary tap carries invalid tokens and port service continues. A programmed hold precedes the first arbitration round. A victim slot can receive early writes only after its final injection. By default both external width and copy width must divide F, keeping full beats within a word. Short final beats are allowed. Writes and prefix moves reserve their destination banks in the same occupancy check as reads.
* The two slots reserve 2 × F × ceil(DK/F) bytes. Add the staging budget and 2D byte latches. The legacy recycle budget counts logical panel and stage bytes only. For D = 8, K = 9 the input payload is 144 + 20 + 16 = 180 bytes. Excluded costs include tags, valid bits, steering logic, PE registers and output storage.

The `banking` object reports count, both skews, reads, extra wait clocks, maximum service rounds, padded bytes per slot and total lane bytes. A nonempty trace field `grants` lists [lane, bank, local byte offset, signed value]. B lanes start at D. Held bytes appear once in the grant log and again when the boundary consumes them.

## Checks and limits

The [generator](../examples/lane_study.py) verifies each C++ matrix with direct signed dot products. The [queue reference](../verify/banking.py) groups operands by matrix diagonal and physical bank, then takes one entry from every queue per clock. [PE replay](../verify/residency.py) checks registers against the resulting enable pattern. [Storage replay](../verify/recycle.py) reconstructs a bank-major byte pool from accepted bus transfers and checks physical port use, held data and boundary taps. The [regression](../tests/test_banking.py) also compares full external calendars, exercises 96 seeded configurations and corrupts observed signals.

The explorer embeds one representative tile per run. Its bars compare all nine tiles of each job together. It offers recorded presets only. In this explorer reads have no extra synchronous latency, routing delay or power model. See [word boundaries](WORDS.md) for the optional split-write mode. Shared A/B banks remain outside the model. No RTL, synthesis or hardware timing claims follow from these results.
