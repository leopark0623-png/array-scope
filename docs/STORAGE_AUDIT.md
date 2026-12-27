# The right transfer can hide a bad refill

When a peer shares the matrix trace reader's memory port, an [output register](OUTPUT_BUFFER.md)
can free a read slot before the consumer accepts its word. On an edge that both
drains and refills the register, two different words matter. The consumer sees
the old word while the next word becomes the register's responsibility.

[Open the offline inspector](../peer-audit.html#refillFault) after extracting
the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip).
Select **Stale word on refill**, step back one edge, then step forward. Compare
**Correct refill** at the same edge. The table gives decimal samples and the
plot shows register data in hexadecimal.

![At edge 15 the receiver takes P0, but P1 inherits the bits of P0](../examples/refill.svg)

## Reproduce the failure

The [driver](../examples/peer_audit.py) compiles a temporary copy of the C++
model with one data write suppressed whenever the output drains and refills
on the same edge. It leaves the normal build intact. In this synthetic run,
eight reads use two slots, alternating delays of two and one, and a receiver
that opens every sixteenth clock starting at edge 15.

| Edge | What the capture shows |
|---:|---|
| 2 | P0 enters the register and releases the first slot. |
| 3 | P2 can use the slot. P0 is still waiting for the consumer. |
| 15 | P0 transfers correctly. The register now owns P1. Its data should be A50001FE. The faulty build retains A50000FF. |
| 16 | The first incorrect word appears on the consumer interface. |
| 31 | The receiver accepts incorrect data for the first time. |

The faulty build delivers seven incorrect words. The matrix result, memory
arbitration, offered IDs and acceptance edges agree with the clean build.
Checking the data at acceptance alone detects this fault 16 clocks later.
Checking the offered data on every edge detects it one clock later.

On the clean run all eight reservations have been released by edge 111.
The last word stays in the register until edge 127. A full capture ending
at any edge from 111 through 126 must fail the drain check. A prefix ending
there can still be consistent.

## Vary the receiver and window

Keep the eight reads and vary the window depth from one through eight.
For each depth, sweep receiver period 1 through 32 with one opening on
the last edge of each period. The [test driver](../examples/peer_audit.py)
checks the first bad sample against the first simultaneous drain and refill
and independently locates the first incorrect transfer in the C++ sink log.

| Receiver period | Runs | Fault activated | Lead over checking accepted data |
|---|---:|---:|---|
| 1 | 8 | 0 | No simultaneous refill |
| 2 | 8 | 7 | 2 clocks |
| 3–32 | 240 | 240 | 3–32 clocks, equal to the period |

The storage check catches all 247 activated cases. The other nine never
exercise the missing write. These counts describe a fixed sweep of one
injected defect. They do not estimate a field failure rate.

## Capture format and independent replay

Both [AS1](PEER_AUDIT.md) and [AS2](ISSUE_PLAN.md) accept `buffered` in
the order field for ordered replies with one output register. Existing
captures retain their original columns. Buffered captures append three
post-edge values after `live,buffered` and before any AS2 reset sample.

| Column | Meaning |
|---|---|
| `released` | Cumulative number of read reservations released |
| `output_id` | Zero-based ID in the register, or −1 when empty |
| `output_word` | Unsigned register data, or zero when empty |

The sink fields describe the offer and handshake on that edge. Live and
buffered counts include the output register after the edge. Released minus
accepted count must be zero or one. The [Python ledger](../verify/two_clients.py)
predicts release dates from replies and delivery counts. The [JavaScript checker](../examples/peer_audit-check.js)
moves transaction records from the read window to a separate register.
Both predict reuse only after the release edge and configured cooldown.
Neither takes observed register contents as input to its prediction.

Run from the project root with Make, C++17, Python 3.10+ and Node.js 18+.
Use unused filenames for the example and run each command separately.

```sh
make peer-audit-check
python3 -B examples/peer_audit.py --export refillFault > fault.csv
python3 -B examples/peer_audit.py --check fault.csv --prefix first.csv
python3 -B examples/peer_audit.py --check first.csv
python3 -B examples/peer_audit.py --export refill > good.csv
python3 -B examples/peer_audit.py --check good.csv
```

Both fault checks exit 1 and report `output_word` at edge 15. The prefix
contains 16 samples plus two header lines. The clean file exits 0 after
128 samples. [Automated tests](../tests/test_storage_audit.py) compare the
two checkers on 64 clean C++ configurations in three capture formats and
384 individual probe edits. They also test early reuse, a changed held
word, invalid columns and truncated drains.

These probes expose internal software state. Hardware would need equivalent
instrumentation. The experiment does not establish RTL equivalence, area,
power, operating frequency or a bound for repeated stalls.
