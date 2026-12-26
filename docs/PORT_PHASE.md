# When the grant moves by one clock

A reader can save a completed reply across reset and still finish later. The [previous experiment](KEEP_SLOTS.md) found that behaviour with a long retry and immediate access to memory. This experiment gives the trace reader only selected request and return slots. Can the same two retention policies swap places without changing port bandwidth?

[Open the offline comparison](../port-phase.html) · [C++ reader](../src/trace_port.hpp) · [Experiment](../examples/port_phase.py) · [Date reference](../verify/trace_reader.py) · [Tag accounting](../verify/port_phase.py)

![One request phase wins by 14 clocks, the next loses by 14 at return phase zero](../examples/port_phase.svg)

## Reproduce

Extract the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip) and open `port-phase.html` locally. Select the first two cells of the top row and inspect word 1 in the transaction tables. The page uses saved results and works offline. Rebuild the captures from the project directory with Make, C++17, Python 3.10+ and Node.js 18+.

```sh
make port-phase-check
python3 -B examples/port_phase.py --phase 0 0
python3 -B examples/port_phase.py --phase 1 0
```

The two commands print head only and both slots, in that order. Each transaction row records word number, tag, local issue edge on the reader clock, request grant, due edge, actual return and cancellation flag. All edges are zero-based. Finish includes drain time and counts clocks from edge zero.

## Control the available bandwidth

The four-job signed matrix workload has two ring words, one staging word, two response slots, three physical IDs, cooldown recovery and a 32-bit receiver ready every fourteenth clock starting at 13. The reader resets at 57, 104, 163, 179, 196 and 215 if still running. Both policies protect the registered head. Only the second keeps a completed younger reply.

Request slots occur at edges congruent to the selected column modulo 8. Return slots occur at edges congruent to the selected row modulo 5. These two periodic masks model capacity left over by other traffic. Each comparison uses the same absolute opportunities. The other clients are implicit. An unused opportunity expires.

The coupled binary accepts `--service 10000000 10000` immediately before `--observe-data` for phase (0, 0). Each mask must contain 1 to 32 binary digits with at least one grant. Omitting the option preserves the previous output. Explicit masks `1 1` reproduce the previous timing with extra diagnostics.

1. Issue reserves a physical ID and a response credit. The oldest ungranted request holds its sequence and ID until accepted. A new issue can use a free slot on the same edge. Queue entries live in the existing tag table.
2. Grant starts the configured first or retry delay. At most one due read returns per open return slot. Earliest due date wins, with lower ID breaking ties. The ring is sampled on actual return before same-edge writes.
3. Reset cancels outstanding reads, including queued requests and same-edge returns. Cancellation releases live credits while physical requests still consume their scheduled resources. Their results are discarded and each ID is reusable one edge after return.

Each `service` sample gives request ID and word (−1 if empty), grant flag, queue length including any new issue before grant, and eligible return count before retirement.

## Follow ID 0 across reset 215

| Request phase | Return phase | Head only | Both slots | Reads | Matrix ready |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 0 | 364 | 350 | 10 → 9 | 132 |
| 1 | 0 | 406 | 420 | 11 → 10 | 132 |

At phase **0**, ID 0 returns on reset 215. Both readers issue and grant word 1 at 216 and receive it at 320. The second reader already holds word 2 and delivers it at 335. The first waits for its retry to return at 335, too late for that edge's sink transfer. It delivers at 349. The final word leaves one receiver period later in each case.

At phase **1**, the previous ID 0 transaction returns earlier at 210. Both readers issue word 1 at 211, then reset at 215. Despite the reset, the queued transaction must take the grant at 217 and drain at 320. The first reader frees ID 2 at 220 and retries at 221. The second reader had used ID 2 for an earlier attempt on word 1. It cannot retry until 276. The two readers deliver word 1 at 335 and 391. Saving the younger reply recovers some of that delay, leaving a 14-clock loss.

## Separate retry cost from the port schedule

| First / retry delay | Both faster | Equal | Both slower |
| --- | ---: | ---: | ---: |
| 12 / 103 | 1 | 27 | 12 |
| 12 / 12 | 0 | 40 | 0 |
| 103 / 103 | 0 | 40 | 0 |

Each row covers all 40 phase pairs. In the short equal-delay control, some scheduled resets occur after completion. The long equal-delay control also ties with the later resets active. These controls isolate the sensitivity of this workload. They cannot predict the distribution of real workloads.

## Independent checks

The C++ reader selects the oldest queued ID every clock. Python reserves a future request slot at issue using a calendar, predicts due dates and independently checks every grant, return, producer enable, matrix and sink beat. A second monitor compares the integrated number of occupied tags with the sum of individual wait, service and return intervals. These are **tag-clocks**. They overlap across IDs and cannot be added to obtain elapsed time.

The [boundary test](../tests/test_port_phase.py) forces three IDs to queue with resets at 14 and 18. Moving the bottleneck from request to return shifts 339 tag-clocks of waiting between the two ports. Both cases finish in 196 clocks. Tests also corrupt each service field, exercise a held request on reset, reject invalid masks and cover mixed matrix shapes and partial transfers.

This is a synthetic C++ timing model. Masks impose a fixed allocation without feedback from competing clients. Tag ages and pending state add control work. Area, clock frequency, RTL agreement and hardware performance remain unmeasured.
