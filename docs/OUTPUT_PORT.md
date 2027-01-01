# Can a faster read delay the whole job?

[Open the offline replay](../output-port.html) · [Three-job setup](PRODUCER_BANKS.md) · [Run the example](../examples/output_port.py)

A reader drains job 0 while the accelerator stores newer matrices. Giving the reader a guaranteed turn can free a bank earlier. It can also delay a write just enough to miss the next publication slot. This experiment measures both effects on one continuous clock.

## Read the three examples

All clocks start at zero. **Finish** is the later of reader completion and job 2 publication. The three runs in each example use identical requests, producer masks and bank counts.

| Banks | Request | Reader mask | Separate finish | Write-first finish | Fair finish |
|---|---:|---|---:|---:|---:|
| 2 | 55 | `010001` | 82 | 90 | 82 |
| 3 | 64 | `000110` | 82 | 82 | 90 |
| 3 | 64 | `000010` | 82 | 88 | 88 |

1. **Earlier reuse.** At clock 55 the write wins. The reader holds −11 across three ineligible clocks. Fair service gives it clock 59, moving its last acceptance from 71 to 67. Job 2 starts at 68 instead of 72. Its first commit offer moves from 89 to 81.
2. **Later publication.** With a third bank, job 2 already has storage. A write wins at 75. Protecting the next read at 76 advances reader completion from 81 to 76. The displaced write moves to 79. The first commit offer moves from 81 to 85, missing the grant at 82. The next grant is at 90.
3. **Reader tail.** Clock 76 is the first collision. Both shared policies defer word 33 until 82. Job 2 publishes at 82, but the reader still needs word 22 from job 0 at 88. Stopping at the producer's last clock would hide the penalty.

## What the port models

Use the [pin probe](../examples/stream_pins.py) with `--producer-banks 2` or `3` and an active reader. Omitting `--output-port` preserves the separate paths. The new option models one shared transfer per clock between a C store and a result read, even if they target different banks.

- The producer bus resolves contention with A/B input first. Only an eligible C store that clears this stage competes for the output slot. A held write alone cannot suppress the reader. When C yields, a pending input can still use the producer bus.
- `--output-port write` lets C win every tie. The finite jobs eventually stop writing. An unbounded write stream could starve the reader.
- `--output-port fair` uses one bit. A store that defeats an eligible reader protects the next eligible read. The bit survives mask gaps and clears on read acceptance. Thus an offered read can lose at most one eligible opportunity. After a store loses to that protection, another store must win before the reader can regain protection. This bound applies at the output arbiter, after producer qualification. It gives no fixed wall-clock latency under arbitrary stalls.
- `reader.mask` gives raw eligibility, indexed by absolute clock modulo mask length. `reader.conflicts` lists [clock, write won] pairs for actual contenders. The acceptance bit at index 4 of each [reader beat](BANK_READER.md) includes arbitration. Unaccepted offers retain their source, offset and value. A commit can coincide with a read because the commit updates metadata only.

Each slot moves one configured beat. The examples allow up to three bytes per write and one signed 32-bit word per read. This is a service constraint with a stable offered value, not a synchronous SRAM implementation. No RAM inference, frequency, silicon area or hardware speedup is claimed.

## Reproduce and challenge the result

Run from the project directory with GNU Make, a C++17 compiler, Python 3 and Node.js 18+.

```sh
make output-port-check
python3 -B examples/output_port.py
```

The [sweep](../tests/test_output_port.py) covers two bank counts, starts 39, 48, 55 and 64, and all 63 nonempty six-bit masks with a one-word reader. The producer uses [the same three matrices](../examples/retained_pins.py), fair input arbitration and a periodic commit grant every eight clocks. The table counts **fair finish minus write-first finish**. The masks receive equal weight.

| Banks | 8 clocks earlier | Tie | 8 clocks later |
|---|---:|---:|---:|
| 2 | 2 | 250 | 0 |
| 3 | 0 | 247 | 5 |

A separate three-bank sweep at clock 64 compares write-first with dedicated reads over widths 1, 2 and 4. In 19 of 189 cases the reader takes 1–6 extra clocks while every physical producer store stays unchanged.

The [Python calendar](../tests/pin_reference.py) numbers eligible reader slots and removes those occupied by successful stores. Its protected slot is the ordinal after a removal. It reconstructs the producer schedule, bank release and signed products independently. A [second check](../tests/reader_reference.py) derives accepted read clocks from verified physical stores. Tests include 180 seeded policy pairs, saturation, boundary requests, invalid configurations and corrupted traces.

The [temporary faulty build](../tests/output_port_fault.py) expires protection on a mask gap. It passes consecutive collisions but diverges at clock 59 in the first example. The final product is still correct. Checking only the matrix would miss the eight-clock regression.

The [replay generator](../tests/output_port_demo.py) checks embedded data against fresh captures. Pass `--write` to regenerate it. Node exercises the controls with a mock DOM. All results here are synthetic software simulations of one reader and three jobs. External RTL comparison remains open.
