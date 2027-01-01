# How long can a store wait?

[Interactive replay](../store-bound.html) · [Python monitor](../examples/store_bound.py) · [Output port policies](OUTPUT_PORT.md)

A store C needs both the operand bus and the output port. An operand fetch I can use the first while a result reader R uses the second. If both arbiters protect a client after it loses an eligible turn, a persistent store can lose **two eligible turns**. The third must succeed. Time with the write mask closed does not spend a turn.

## Bound and assumptions

Start at the first clock with a valid C beat and keep its identity and data stable through acceptance. Use `--pin-bus fair` and `--output-port fair`, three uninterrupted jobs and a nonempty periodic write mask. Let G be the largest distance between successive ones, including wraparound. For example, `10010` has gaps 3 and 2, hence G = 3.

1. The [input arbiter](../src/stream_pins.hpp) and [reader arbiter](../src/sink.hpp) each remember one protected client. Only a successful C transfer can create protection, by displacing an eligible client.
2. Whenever C is eligible but loses, at least one protected client transfers and clears its protection. Both can transfer together. With no C grant in between, the number of protections strictly decreases on each such denial.
3. At most two protections can exist. The first opportunity arrives within G − 1 clocks and each subsequent one within G clocks. Therefore acceptance clock minus first offer clock is at most **3G − 1**. Including the acceptance edge, at most 3G samples are needed.

### The mask lengths also matter

Let H be the larger maximum gap of the I and R masks. Both masks must have at least one open slot per period, and a displaced client must keep its request valid. If C first appears at clock t, any existing protection was created at or before t − 1. Each protected client must take its next open slot, even when C is ineligible. Both protections are therefore gone by the end of t + H − 1 unless C has already succeeded. The next open write slot is at most G clocks later.

Combining the arguments gives **elapsed clocks ≤ min(3G, H + G) − 1**. The probe accepts masks of at most 64 bits, so **127 clocks** is the absolute limit under these assumptions. Specific mask phases can give a shorter wait.

This bounds one offered beat. Gathering, computation, bank allocation, later beats and commit are outside the interval. Reset, withdrawal of a held request, a permanently closed port or a different arbitration policy invalidate these assumptions. No fixed deadline in seconds follows from these simulations.

## A tight example

Select a gap of four in the replay. The two read clients have different service periods. I gets one opportunity every eight clocks and R every four. The producer writes one byte at a time.

| Clock | Event | Protections after the edge |
|---:|---|---|
| 192 | The previous C beat wins against I and R | I and R |
| 193 | The next byte is offered with the mask closed | I and R |
| 196 | R takes the output port | I |
| 200 | I takes the input bus. R also transfers | None |
| 204 | C writes the held byte | R |

The byte waits 11 clocks. Two are eligible denials and nine are closed-mask clocks. At 200 only I has priority. R can also transfer because C is already blocked. Counting both transfers as separate denied writes would double count this edge.

| G | First offer | Acceptance | Elapsed | Eligible denials |
|---:|---:|---:|---:|---:|
| 1 | 65 | 67 | 2 | 2 |
| 4 | 193 | 204 | 11 | 2 |
| 8 | 385 | 408 | 23 | 2 |
| 16 | 769 | 816 | 47 | 2 |
| 32 | 1537 | 1632 | 95 | 2 |
| 64 | 2113 | 2240 | 127 | 1 |

At G = 64 all three masks open together every 64 clocks. The write at 2112 displaces both clients. They transfer together at 2176 and the new byte succeeds at 2240. Just one denial plus 126 closed clocks reaches the absolute limit.

The [generator](../examples/store_bound.py) runs a dedicated-port control to locate a contended store, then aligns the reader request to that clock. Three banks prevent that control read from stalling bank reuse. The shared run uses the same synthetic operands. Every integer G from 1 through 32 attains equality. This family uses an input mask of length 2G, limited to 64 by the probe.

## Reproduce the checks

Use a C++17 compiler, GNU Make, Python 3 and Node.js 18+ in the project directory.

```sh
make store-bound-check
python3 -B examples/store_bound.py
```

- [Reachability](../tests/composed_states.cpp) exercises both production arbiter implementations. It explores all valid and slot combinations from each reachable state, retaining unaccepted offers. The monitor tracks held status and losses separately for each client. It finds 30 reachable states, 576 legal transitions and 36 grant transitions after two lost opportunities. This is the finite arbitration model. Payloads, tile scheduling and memory contents are outside that enumeration.
- [End-to-end tests](../tests/test_store_bound.py) compare the C++ probe with the independent Python event calendar and reader reference. A separate trace monitor reconstructs priorities from prior losses without reading the hardware-model protection bits. Cases include 343 triples of nonempty three-bit masks, 100 seeded jobs, all 33 examples, a pending input at tile drain and deliberately corrupted traces.
- [Fault injection](../tests/store_bound_fault.py) keeps reader priority set after acceptance in a temporary C++ build. The same byte then loses a third turn. The monitor rejects clocks 67, 204 and 1632 for gaps 1, 4 and 32 respectively, even though the middle and final products still match.
- [Replay generation](../tests/store_bound_demo.py) compares embedded events against fresh captures. Pass `--write` to regenerate the page. A Node mock DOM tests its controls. All timing is from the software model. External RTL comparison is pending.
