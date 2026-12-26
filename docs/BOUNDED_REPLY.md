# When does read priority help?

A blocked matrix merge cannot progress until its read returns. An older write acknowledgement (ACK) can use the only retirement slot even when the read data is already available. Giving the read priority can also change which requests exist when a reset hits.

[Open the offline comparison](../trace-reader.html#bounded-reply) after extracting the project. Pick **Faster**, **Tie** or **Slower** and drag the clock slider. Each pair of rows shows arrivals above retirements. IDs are local to each run and can diverge once the request sequences change.

![Read 8 retires ahead of two writes at clock 87](../examples/bounded_reply.svg)

## Three matched experiments

All cases multiply a signed 2 × 4 matrix by a 4 × 4 matrix in two passes. The replacement job negates the left operand. Both policies must return the same eight integers, including the last pair `[-96, 35]`. Clock indices start at zero. Publication times count all elapsed clocks through the final result.

| Case | Ordered | Bounded | What changes |
| --- | ---: | ---: | --- |
| Faster | 113 | 100 | Read 8 arrives at 85. At 87 it passes writes 6 and 7, which now retire at 88 and 98. |
| Tie | 97 | 97 | Read 8 passes write 7 at 80. Read 9 arrives at 84, but write 7 has used its allowance. Write 7 retires at 85 and read 9 at 90. |
| Slower | 107 | 112 | At 40 read 4 passes write 3. This allows another read at 43 just before reset at 45. |

**Why save 13 clocks when the first read moves by 11?** The bounded run reaches address 6 at 93. Write 7 still owns the pair `[-4, 23]` and forwards it directly. The ordered run releases write 7 at 88 and requests that pair again at 104. Its tenth external request retires at 109. The bounded run needs only nine requests.

**Why lose five?** Reset cancels the extra read but cannot release its tag immediately. The old write still updates its captured address at 50. The discarded read uses the shared port at 55, moving the replacement installation from 61 to 66. The last write drains at 110 instead of 105.

In the event summary, J waits for a read, R requests one, Y forwards from a pending write and K consumes a retained pair. M merges, C commits, Z drains and V publishes. G handles descriptor traffic and X resets the producer.

## Rule and cost

Both policies use the [split admission rule](SPLIT_REPLY.md) with four request slots, two read credits and one arrival per elapsed clock. Both use a 44-byte modeled payload budget. An acknowledgement occupies its original store slot. The new `--reserve bounded` option adds one logical flag per request slot (four bits here), a search for the first returned read and comparisons against older entries. Those control costs are outside the payload budget. The simulator does not estimate clock frequency or synthesized area.

The [controller](../src/posted.hpp) selects only on a granted retirement edge. A blocking read can pass the older arrivals only if it heads the read FIFO, belongs to the live job and all skipped entries are unpassed writes to other aligned pairs. It marks **every** skipped write. Neither reset nor a later arrival clears a mark. The write keeps its address fence until retirement. Cancelled reads cannot jump the queue. Panel arbitration stays outside the blocking read window.

An ACK with *k* earlier arrivals can wait for at most *k + 1* other spill retirements. Each older reply can leave once and at most one later read can pass that ACK. This bound counts granted spill retirements. Backpressure, a reset or a competing panel can still delay a grant in elapsed time.

## Reproduce

Run `make bounded-reply-check` from the project directory with a C++17 compiler, Python 3.10+, Make and Node.js. It builds the coupled model, runs [directed tests](../tests/test_bounded_reply.py), regenerates the [comparison](../examples/bounded_reply.py) in memory, checks the bundled data and tests 48 slider positions with a Node DOM stub.

```sh
python3 -B - <<'PY'
from examples.bounded_reply import FAST, LIMIT, SLOW, replay, timeline
for case in (FAST, LIMIT, SLOW):
    ordered, bounded = replay(case)
    print(case, ordered['publication_clocks'], bounded['publication_clocks'])
    print([(t, row) for t, row in enumerate(timeline(bounded)) if row[3]])
PY
```

| Synthetic grid | Pairs | Changed order | Earlier | Tied | Later | Ordered clocks | Bounded clocks |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Previous split experiment | 300 | 24 | 18 | 282 | 0 | 48,631 | 48,397 |
| Reset boundary | 640 | 278 | 160 | 468 | 12 | 80,008 | 78,328 |

The first grid retains the prior resets, masks and delay assignments. The second uses resets 38 through 45, one grant every 5 through 9 local clocks, replacement write delays of 1, 4, 9 or 18, read delays of 1 or 2 and capture delays of 12 or 64. Old reads take one clock in the second grid. Both grids use one clock for old writes. No result estimates a real workload distribution.

The [Python calendar](../verify/posted.py) reconstructs physical arrival times from issue deadlines and the serialized link. A [separate audit](../verify/split_reply.py) uses the trace to check the owner, address and prior passes at each out-of-order grant. The [arrival checker](../verify/spill_arrivals.py) matches lifetimes by ID and checks queue occupancy on every elapsed clock. In the tie case, forcing read 9 to pass the same write again must fail at 85. Removing the pass guard in a local C++ mutation also made the model merge at 86 while the reference still waited. These are software tests with synthetic operands. RTL equivalence and hardware measurements remain open.
