# Reset at the commit edge

[ArrayScope](../README.md) · [Interactive reset sweep](../bank-reset.html) · [Two input pairs](../examples/bank-reset.txt) · [Every cut](../examples/bank-reset.csv)

A local bank read can be in flight while the next panel is partially copied. A result can also occupy every output byte without being visible. Reset has to cancel both kinds of work before a different matrix multiply takes over.

## Move reset by one clock

Extract the ZIP and open `bank-reset.html`. Select **Elastic refill**. Original and replacement operands differ, but both jobs multiply 4 × 3 by 3 × 5 signed matrices on a 3 × 3 mesh. Twenty INT32 results occupy 80 bytes. All times are zero-based simulated clocks.

| Reset at | What would have happened | What survives | Published result |
|---:|---|---|---|
| 18 | Accept the packet issued at 15 after two holds, then issue again | Neither action executes. Three staged bytes are also invalidated | Replacement at 128 |
| 25 | Write the two-byte suffix of a split beat | The pending suffix and three uncopied bytes are invalidated | Replacement at 134 |
| 112 | Wait for commit permission | All 80 provisional bytes are discarded | Replacement at 224 |
| 113 | Accept the commit | Reset still wins and discards all 80 bytes | Replacement at 224 |
| 114 | The run already ended | The original 80 bytes remain visible | Original at 113 |

Use **Commit edge** followed by **One clock later**. There is no extra idle clock at 114. The simulator stops at the successful commit, so the final selection is a control outside the run.

## Recovery cost

The read, write, local response and commit masks are `101`, `01`, `10011` and `001`. Their positions follow absolute time through reset. A cold restart can therefore have different costs at different cuts. Recovery counts clocks from the first post-reset edge through the successful commit, inclusive.

| Policy | In-run reset edges | Blocked returns cancelled | Same-edge refills prevented | Recovery range |
|---|---:|---:|---:|---:|
| Serial | 129 | 12 | 0 | 124–132 clocks |
| Elastic | 114 | 14 | 18 | 109–114 clocks |

Each policy also has seven cuts with a pending suffix and one after-completion control. Counts can overlap. All 243 in-run cuts committed the replacement. Both controls kept the original. This is an exhaustive sweep for these two synthetic schedules only.

## Reproduce

Run from the project root with Make, C++17, Python 3 and Node.js.

```sh
make
python3 -B examples/bank_reset_study.py --check
python3 -B -m unittest discover -s tests -p test_bank_reset.py -v
node tests/bank_reset.cjs
python3 -B tests/reset_faults.py
build/arrayscope --resume 1 --order snake --size 3 --banks 4 --bandwidth 3 \
  --copy-width 1 --stage 3 --recycle 1 --split-words 1 --read-ready 101 \
  --write-ready 01 --response elastic --response-ready 10011 --reset-at 113 \
  --replace 1 --commit-ready 001 --trace 1 --inspect 1 --tap 1 --audit-output 1 \
  < examples/bank-reset.txt > cut113.json
python3 -B verify/stores.py examples/bank-reset.txt cut113.json
```

The [study](../examples/bank_reset_study.py) verifies the unchanged prefix, every inspected PE register, physical slot contents and the output journal. The CSV describes the original operation that would have used the reset edge. `original_ready` refers to the local response only. A missing issue uses −1. Recovery is blank outside the run.

The [regression](../tests/test_bank_reset.py) independently builds two bus and bank schedules, rotates all service masks for the retry, and compares every trace field. It also checks 96 seeded same-job retries. In a separate 12 × 6 × 7 case, reset at 229 cancels both the outstanding packet from 227 and a one-byte suffix. The tests inject stale grants, response leaks, false visibility and a stale stored byte.

The [fault experiment](../tests/reset_faults.py) compiles temporary copies of the C++ model. Leaving the response, suffix or prefix live triggers a misaligned response, a read during a fragment or a prefix gap respectively. Ignoring reset at commit is more subtle. The altered program exits normally but publishes generation 0 at clock 113. The expected winner is generation 1. The test checks these specific outcomes and leaves the project sources untouched.

## Contract and limits

Use [registered bank responses](RESPONSES.md) for reset with explicit copying. The reset edge accepts no bus beat, injects no operands, issues no requests and performs no copy or publication. The next edge starts with empty slots and a cleared mesh. Omitting `--replace 1` retries the same operands. Replacement requires identical M, K and N so both generations share one bank geometry. Scripted delays and retained snapshots are excluded.

When reset occurs, `cancelled.issued` identifies the outstanding packet or −1, `prefix` counts uncopied bytes and `suffix` counts buffered split bytes. These are separate from discarded output bytes. Activity counters include work before the cut. Split beats are counted on acceptance, demand fragment clocks only on execution. No reset means no `cancelled` field.

The local response register belongs to the reset domain. See [late replies](LATE.md) for a separate single-tile experiment with repeated resets and outstanding requests. Repeated resets in this multi-tile path, asynchronous crossings, RTL equivalence, synthesis and device measurements remain unverified.
