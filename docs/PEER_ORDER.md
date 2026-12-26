# Which response goes first?

A peer and a matrix trace reader share request and return channels. A peer read can finish before an older read. If the consumer needs words in sequence, should the port send the early reply now? This experiment keeps four reserved data slots and changes only the selection rule within the peer.

[Replay the three cases](../peer-order.html) · [C++ selector](../src/two_clients.hpp) · [Independent ledger](../verify/two_clients.py) · [Regression tests](../tests/test_peer_order.py)

![At edge 66 the earliest-due policy returns P3. The oldest-ready policy returns P0, which lets the consumer start earlier.](../examples/peer_order.svg)

## Reproduce

Extract the [source ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip) and open `peer-order.html` offline. At edge 66 compare the diamonds in the first and fourth rows of each group. Step back to edge 48 to see why a newly mature read must wait. The graph follows groups of four consecutive reads. The table includes all active reads.

From the project directory, use Make, C++17, Python 3.10+ and Node.js 18+.

```sh
make peer-order-check
python3 -B examples/peer_order.py --case blocked
python3 -B examples/peer_order.py --case reset
python3 -B examples/peer_order.py --case reuse
```

The [driver](../examples/peer_order.py) prints grant, due, first offer, return and sink acceptance edges for each peer sequence number. Trace rows contain sequence, tag, issue, grant, due, return and stale flag. Edges start at zero. Completion counts include the last edge. Regenerate the local captures with `python3 -B examples/peer_order.py --write`, then the figure with `node tests/peer_order.cjs --write`.

## Three policies, one consumer

- **Ordered** waits for the first request still missing a reply.
- **Earliest due** (`tagged`) picks the earliest maturity date among ready replies, breaking ties by sequence.
- **Oldest ready** (`oldest`) picks the smallest sequence number among ready replies.

All three lock an offer even when the port is closed. They release it only on transfer. The two overtaking policies use the sequence number to locate the reserved slot. A filled slot waits until all prior words have been accepted. On a stalled sink, both the word and sequence must stay stable. The [window contract](PEER_WINDOW.md) still governs slot reuse and same-edge forwarding. Reset kills trace reads only.

Insert `--peer-order MODE PATTERN` before `--peer-window` in a coupled command. For the first example the suffix is `--service 00001 000000100000 --peer-order oldest 39,1,1,1 --peer-window 4 000001000 --peer rr 20 8 39 0 --observe-data`. The pattern repeats by sequence number, independent of stalls. It contains 1 to 32 delays of 1 to 256 clocks each. Its first value must equal the original latency argument. Omitting the option preserves constant latency and ordered replies.

## Three experiments

Every run uses the same four signed matrix jobs, a one-word trace ring, no staging, two trace tags and an 8-bit trace sink ready every third edge. Trace latency is 18 clocks initially and 79 on retry. The reader retains completed slots through resets at 68, 134 and 148. Both channels use round robin. Peer slot cooldown is zero. Each calendar entry below gives period / phase. It opens when the edge modulo period equals phase.

| Case | Reads | Start | Delays | Request | Return | Peer sink |
| --- | ---: | ---: | --- | ---: | ---: | ---: |
| blocked | 20 | 8 | 39, 1, 1, 1 | 5 / 4 | 12 / 6 | 9 / 5 |
| reset | 8 | 12 | 45, 1, 1, 1 | 6 / 5 | 6 / 5 | 9 / 8 |
| reuse | 8 | 0 | 2, 14, 46, 38 | 5 / 0 | 14 / 13 | 2 / 1 |

| Case | Policy | Matrix ready | Peer done | Overall | Buffered word-clocks |
| --- | --- | ---: | ---: | ---: | ---: |
| blocked | ordered | 339 | 357 | 357 | 97 |
| blocked | tagged | 339 | 402 | 402 | 886 |
| blocked | oldest | 339 | 375 | 375 | 658 |
| reset | ordered | 333 | 153 | 333 | 42 |
| reset | tagged | 159 | 153 | 159 | 258 |
| reset | oldest | 159 | 153 | 159 | 258 |
| reuse | ordered | 351 | 154 | 351 | 0 |
| reuse | tagged | 336 | 182 | 336 | 104 |
| reuse | oldest | 351 | 140 | 351 | 44 |

**Blocked.** In both overtaking runs, P2 holds the return offer from 31 through 54. P0 becomes due at 48. At the next selection, earliest due chooses P3, mature since 30. Oldest ready chooses P0. P0 reaches the sink at 95 versus 68. Changing priority recovers 27 clocks overall, but ordered still wins. Removing every reset gives 339, 384 and 348 clocks in table order, preserving the 45-clock penalty.

**Reset.** With ordered replies, P0 wins at 65. Trace read T1 returns stale at 71 after reset at 68. When the peer sends younger words early, the arbiter's turn changes. T1 wins at 65, survives reset and avoids repeated cancellation. The peer finishes in 153 clocks either way. Without resets the three totals are 162, 159 and 159. Most of the 174-clock improvement depends on reset timing.

**Reuse.** At 69, oldest ready returns P2 instead of P5. The sink accepts P2 immediately. Its slot can take P6 at 70, delaying the trace retry grant to 75. The peer saves 42 clocks while the matrix loses 15. The last matrix result determines the finish.

## How often does the ranking change?

The sweep varies every combination of request, return and peer sink phases for each row of input parameters. The two columns compare overall completion. Each cell lists faster / tied / slower for the first policy.

| Case | Phase triples | Earliest due vs ordered | Oldest ready vs earliest due |
| --- | ---: | ---: | ---: |
| blocked | 540 | 0 / 2 / 538 | 515 / 25 / 0 |
| reset | 324 | 85 / 239 / 0 | 0 / 324 / 0 |
| reuse | 140 | 41 / 99 / 0 | 0 / 139 / 1 |

These are selected synthetic workloads. The counts cover their phases and do not predict frequencies in deployed hardware.

## Verification and limits

The C++ selector scans a circular window. Python schedules each grant on a heap. For oldest ready it moves mature events to a second heap keyed by sequence and reserves the offered winner separately. The checker reconstructs both channel grants, every sink word, occupancy and the last clock. Separate tests corrupt the return ID, handshake, buffered count and sink data. Fixed delays must reproduce the original capture under each policy.

For request i let H be the latest due edge through i, D the depth, R the return period and S the sink period. At H every remaining read through i is mature. At most D reservations are live, including any locked offer. New requests issued at or after H mature later and have higher sequence numbers. They cannot outrank this prefix. Each continuously waiting client gets at least one of two open slots. The checker therefore requires return before H + 2DR and acceptance before H + 2DR + DS. This bound assumes positive delays, ordered delivery and recurring service.

Buffered word-clocks sum acceptance minus return over all peer words. The separate `blocked` counter samples after return but before sink consumption, counting only words behind an earlier unconsumed read. The driver cross-checks both totals against per-read dates. Equal data capacity does not establish equal hardware cost. The model uses synthetic peer data and shares trace bandwidth, not the matrix operand path. Selector area, timing, RTL equivalence and device performance remain unmeasured.
