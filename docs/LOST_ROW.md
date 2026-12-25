# Diagnose a missing installation record

[Try dropping a row](../lost-row.html) · [Inspect the decoder](../verify/dropout.py) · [Replay the experiment](../examples/lost_row.py)

A setup logger records the row count M, inner dimension K, column count N and pass depth D each time a job is installed. Suppose a capture loses one complete row and has no timestamps or job IDs. Can we still tell which wire supplied the wrong bit?

![Job 5 missing. The original scan isolates 725 faults and the revised scan isolates 1457.](../examples/lost.svg)

## Reproduce the failure

Run from the extracted project with Python 3.10+, Make, a C++17 compiler and Node.js.

```sh
make lost-row-check
python3 -m verify.dropout --baseline examples/lost-six.json
python3 -m verify.dropout examples/lost-seven.json
```

The two diagnosis commands intentionally return nonzero statuses. Run them individually. Both infer missing job 5, counting from 1. Bit indices start at 0. A copy lists its destination before its source.

| Input | Compatible sources for M0 | Exit |
|---|---|---:|
| [Five surviving records](../examples/lost-six.json) | M1 or D7 | 3 |
| [Six surviving records](../examples/lost-seven.json) | M1 only | 1 |

[The temporary C++ variant](../examples/wide_mutation.py) copies bit 1 of the row count into bit 0 of its logged value and skips the fifth installation sample. The driver checks that the rest of the execution, including final output, stays identical. Only the four observed fields per surviving installation enter the decoder. On the original plan M1 and D7 differ only in job 5. Losing that observation makes both explanations equally consistent.

The CLI assumes the seven-job plan unless given `--baseline`. Supply a JSON array of ordered four-integer rows, one per diagnostic job, excluding the terminal sentinel. A complete scan is also accepted. Exit 0 means only a healthy trace fits, 1 a unique fault, 2 invalid input or alignment, 3 multiple explanations and 4 no compatible explanation after alignment. Even a healthy-looking baseline can be ambiguous. The strict [cycle audit](PAYLOAD.md) still rejects incomplete data.

## Two independent checks on the input design

**Align each row.** A single stuck bit or copy changes at most one bit in a record. A swap changes at most two. Compare a surviving record with each planned row by counting differing bits across the four fields. The minimum distance between any two planned rows is 14 in the original plan and 13 in the new plan. A record within two bits of its source therefore has exactly one possible job. Reject repeats and reversals. Infer the omitted index from the ordered matches.

**Separate the columns.** Read each variable bit across the jobs as a binary signature. After one omission, every pair must still differ, including the two constant signatures used to diagnose stuck bits. Six original jobs leave only five observations and at most 30 nonconstant signatures for 31 lines. Seven jobs are the minimum for this guarantee.

| Job | M | K | N | D |
|---:|---:|---:|---:|---:|
| 1 | 15 | 2357 | 12 | 28 |
| 2 | 3 | 2191 | 6 | 59 |
| 3 | 16 | 1929 | 14 | 128 |
| 4 | 15 | 4096 | 16 | 128 |
| 5 | 9 | 2665 | 16 | 83 |
| 6 | 10 | 3162 | 15 | 10 |
| 7 | 16 | 4096 | 11 | 126 |

The 31 columns are distinct and each contains two or four ones. Equal parity forces any two different columns to differ in at least two positions. Each column also differs from both constants in at least two positions. Removing a single position cannot make a pair identical. [Tests](../tests/test_dropout.py) check these properties as well as legal matrix dimensions. For example, setting the K field's top bit requires exactly 4096, so every lower K bit must be zero on those jobs.

## Detection versus localization

For every loss position, a separate oracle groups identical edited records using full tuples. It checks the decoder's entire candidate set for each group. The experiment covers the healthy run and all 62 stuck values, 930 directed copies and 465 swaps. Faults are applied to software captures after execution for this sweep. The compiled logger variant above exercises one specific case.

| Missing job | Unique fault | Detected but ambiguous | Hidden among healthy records |
|---|---:|---:|---:|
| None, either plan | 1,457 | 0 | 0 |
| 1 of 6 | 908 | 524 | 25 |
| 2 of 6 | 969 | 466 | 22 |
| 3 of 6 | 847 | 582 | 28 |
| 4 of 6 | 908 | 526 | 23 |
| 5 of 6 | 725 | 698 | 34 |
| 6 of 6 | 908 | 524 | 25 |
| Any one of 7 | 1,457 | 0 | 0 |

## Cost and scope

[The scan](../examples/payload.py) cancels each job immediately after installation. With open grants and tag settings 2, 4, 1, each installation and reset takes seven model clocks. A final 1×1 product of 72 adds twelve clocks. The total rises from 54 to 61 clocks (+13%). Simply appending one job cannot work. In the original six, M4 is high only on job 1 and M2 only on job 5. Each would need a second high value to remain distinguishable from zero after a loss. Setting both in the extra job requires M of at least 20, beyond the limit of 16. The redesigned plan changes all seven shapes.

Separately, the seven complete synthetic products take 142,377 model clocks. Their installed settings match the short scan and the Python reference checks timing and arithmetic. These products have different dimensions from the original six, so their runtimes cannot establish a speedup.

This experiment assumes a known plan, at most one lost row, preserved order and at most one persistent fault on the 31 variable bit positions. It does not correct arbitrary corrupted records. Unsupported failures may mimic a valid case. The results concern a software model and logger. Hardware area, timing and RTL equivalence remain unmeasured.
