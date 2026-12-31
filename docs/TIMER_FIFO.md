# When the same timer tag comes back

[Offline replay](../timer-fifo.html) · [C++ queue](../src/timer_fifo.hpp) · [Experiment](../examples/timer_fifo.py) · [Reference and tests](../tests/test_timer_fifo.py)

A soft reset cancels the matrix controller's work. A timer in another reset domain still owes a response. If the receiver stops accepting words, that response can survive two restarts. A one-bit tag flips twice and the old word looks current again.

The [earlier channel](READ_CHANNEL.md) let a late reading expire in isolation. Here the queue has one to four slots and retained words compete for service. We use the same job 51 observation and [pause policy](LATE_READ.md). The question is whether the policy receives the intended observation.

## Replay a failure

Extract the project ZIP, open the replay and select **Two resets**. Each attempt starts cold at phase 1,854. The first two attempts use batch A and reset one edge after capturing job 51. The last uses B. The consumer first accepts a word one clock after the last capture.

| Age | Offered tag | Timer value | Queue action | Current request |
|---:|---:|---:|---|---|
| 0 | 0 | 10,832 | Hold A and append B in slot 2 | Owns slot 2 |
| 1 | 0 | 10,832 | Remove first A from slot 0 | Ignore |
| 2 | 1 | 10,832 | Remove second A from slot 1 | Ignore |
| 3 | 0 | 10,986 | Remove B from slot 2 | Use once |

A deliberately faulty consumer accepts the first matching bit at age 1. Its reading is below the 10,861 threshold. It moves the last two-clock pause from job 55 to job 59. The true reading keeps 55. The earlier pauses follow jobs 20 and 47. Only the final batch enters the totals.

| Final batch | Calendar switches after | Slot ownership | Tag only | Added clocks |
|---|---|---:|---:|---:|
| A after two B attempts | 35 and 56 | 58,754 | 58,942 | 188 |
| B after two A attempts | 49 and 50 | 58,778 | 59,114 | 336 |

Try **Deadline tie** and **One clock late**. For final A, two stale responses take the first two service edges. Starting service at age 3,700 delivers A at its deadline of 3,702. Starting at 3,701 misses it. The late word still drains. It cannot revise the schedule.

## Why a slot works

A capture may use only a free slot. That index remains occupied until its word leaves the FIFO. The client stores its index plus a valid bit. It revokes ownership on reset, delivery or deadline. During a simultaneous removal and insertion, compare the old owner before allocating the freed slot. Even when both tag and data repeat, an older word cannot occupy the current slot. This relies on one live client request and a local, ordered queue with no further return pipeline. An external copy of a released slot number would need its own lifetime protection.

The model keeps a one-bit tag per word for the comparison. At depth four the logical data and tags need 68 bits, and the owner needs two index bits and one valid bit. These figures exclude pointers, occupancy, control and implementation overhead. The C++ class reserves space for four entries at all depths. These are logical field widths, with no synthesis or area claim.

## Edge contract

1. Observe the pre-edge head, stable while blocked. A client reset toggles the bit and revokes the owner. It suppresses transfers even if ready is high. Queue contents survive.
2. Otherwise remove a valid head when ready. Apply it only if it belongs to the current read. A transfer wins a tie with the deadline.
3. Expire the owner at the deadline. A capture on a different edge may use a slot freed on that edge. New words first appear on a later edge.
4. If full after removal, drop the optional sample and keep the provisional pause. The array never waits for space. There is no retry or bypass.

## Reproduce

Use Make, C++17, Python 3.10+ and Node.js 18+ from the project directory.

```sh
make timer-fifo-check
python3 -B examples/timer_fifo.py
printf '%s\n' '3 0 0 0 10832 0 0 1 1 -1 0 0 0 0 10832 0 0 1 1 -1 0 0 0 0 10986 0 0 0 1 -1 0 0 0 1 -1 0 0 0 1 -1 0' | build/timer-fifo
```

The last command compresses the idle gaps to zero. The last three response flags for delivery must be 0, 0, 1. Each input line starts with depth and contains groups of five integers in the order quiet clocks, reset, ready, sample (−1 absent or 0…65535), deadline. Quiet clocks have no events and ready low. Each group then advances one explicit edge. Output columns are clock, offered tag, offered value, removed, delivered, stored and post-edge occupancy. An empty offer uses −1 for both fields. Each stream ends with `end`. The driver rejects invalid values, overlapping active reads, reset with capture or deadline, capture on deadline, incomplete records and streams exceeding a million edges.

## Coverage and tradeoffs

The 240 synthetic cases cross two final batches, zero through four prior resets, four depths and six service openings. The opening is at capture, age one, or −2, −1, 0 or +1 relative to the deadline. Ready lasts five clocks. Each reset edge also asserts ready to exercise reset priority. Cold launches wait for the same phase in the 2,112-clock calendar. The two comparison paths share admission and drain timing. The tag-only fault accepts the first matching return after a successful capture through the deadline.

| Slots | Cases | Full drops | Admitted but expired | Different readings including absence | Different pause decisions |
|---:|---:|---:|---:|---:|---:|
| 1 | 60 | 40 | 2 | 0 | 0 |
| 2 | 60 | 30 | 6 | 2 | 2 |
| 3 | 60 | 20 | 12 | 12 | 10 |
| 4 | 60 | 10 | 20 | 18 | 14 |

More storage admits more requests, including requests behind a long queue of obsolete replies. A zero mismatch count at depth one hides 40 dropped samples. These directed cases do not estimate a field error rate.

* A Python deque uses unbounded capture clocks as identities. It checks 99,840 five-edge streams over the test alphabet and 15,948 seeded longer-stream edges. A separate case repeats both tag and payload.
* A closed-form service calculation checks admission and useful arrival for all 240 scenarios. Python feeds the chosen reading to the existing C++ controller. Four 64-job paths from the two example pairs run through the C++ flight simulator with matrix and duration checks.
* The JSON from `python3 -B examples/timer_fifo.py --json` must match the offline page. Node checks the controls and event tables. Run `make late-feedback-check` for the wider suite.

This is a cycle-stepped software transport connected to the scheduler by trace replay. The timer samples are exact. The queue shares a clock with the controller. Analog clock crossings, reordering, a shared memory port, RTL behavior and board timing remain untested.
