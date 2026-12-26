# How many reads should share the port?

A deeper queue lets one client hide memory latency. Can it also slow the accelerator? Here a second client competes with the trace reader. If the reader falls behind and the trace ring fills, the matrix engine waits for space to log its next result.

[Open the replay](../peer-window.html) · [C++ slots](../src/two_clients.hpp) · [Python ledger](../verify/two_clients.py) · [Tests](../tests/test_peer_window.py)

![Increasing the limit from one to four reads saves the peer 112 clocks but costs the matrix 21 clocks.](../examples/peer_window.svg)

## Reproduce the reversal

Extract the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip). Open `peer-window.html` locally. At edge 150 compare the request winners. Move to edge 239 and check whether the matrix can advance. Change **Trace ring** to **2 words** and repeat. The page replays saved model events offline.

Use Make, C++17, Python 3.10+ and Node.js 18+ from the project directory.

```sh
make peer-window-check
python3 -B examples/peer_window.py --case contest
python3 -B examples/peer_window.py --case overlap
```

The [driver](../examples/peer_window.py) prints the one-word runs in increasing depth. Each peer row gives grant, return and acceptance edges. Trace reads list sequence, tag, issue, grant, due, return and stale flag. Hold intervals exclude the end edge. Edges and sequence numbers start at zero. Completion includes the last edge. Use `--write` in place of `--case contest` to regenerate the data for both workloads, then `node tests/peer_window.cjs --write` for the figure.

## What changed on edge 150?

Four signed matrix jobs produce four trace words. The trace reader has two tags, one ring word, no staging and an 8-bit sink ready every third clock. Reader resets at 68, 134 and 148 cancel outstanding reads. A first read takes 18 clocks after grant to become eligible for return. A retry takes 79. Completed trace slots survive reset. The peer starts at 10, has no cooldown and uses a separate sink. Both channels use round robin.

| Workload | Peer reads | Delay | Request period / phase | Return period / phase | Peer sink period / phase |
| --- | ---: | ---: | ---: | ---: | ---: |
| contest | 12 | 10 | 10 / 0 | 1 / 0 | 16 / 10 |
| overlap | 20 | 18 | 7 / 1 | 10 / 4 | 11 / 7 |

A channel opens when edge modulo period equals phase. In **contest**, a one-slot peer cannot bid at edge 150 because its previous word is held until 154. At depth four, peer read 10 wins at 150. Trace retry 1 waits until 160. Its return moves from 229 to 239. Byte serialization pushes trace acceptance from 239 to 251. The next trace word also slips, from 269 to 290. The engine spends 12 extra clocks in its second hold and 9 extra in its third. The same 132 active clocks now take 336 elapsed clocks.

| Workload | Ring words | Peer slots | Peer done | Trace done | Matrix ready | Overall | Peer slot-clocks |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| contest | 1 | 1 | 315 | 300 | 315 | 315 | 202 |
| contest | 1 | 4 | 203 | 321 | 336 | 336 | 278 |
| contest | 2 | 1 | 315 | 294 | 306 | 315 | 200 |
| contest | 2 | 4 | 219 | 294 | 306 | 306 | 280 |
| overlap | 1 | 1 | 646 | 315 | 321 | 646 | 546 |
| overlap | 1 | 4 | 283 | 336 | 342 | 342 | 839 |
| overlap | 1 | 8 | 283 | 336 | 342 | 342 | 1203 |

Changing only the ring to two words removes the 21-clock loss and saves nine clocks overall. As a separate control, removing all trace resets at one word gives matrix completion at 156 for both depths. In **overlap**, depth eight holds reservations for 364 more slot-clocks than four with no further gain. A slot-clock counts one occupied reservation for one interval. Each logical slot can hold a 32-bit word plus control state. The simulator allocates the maximum array in every run.

Vary every request, return and peer sink phase at the original periods, keeping one trace word and all other settings fixed within each pair.

| Four slots compared with one | Earlier | Same | Later | Range of overall change in clocks |
| --- | ---: | ---: | ---: | ---: |
| contest | 105 | 49 | 6 | −144 to +21 |
| overlap | 770 | 0 | 0 | −407 to −269 |

These are exhaustive phase counts for two selected synthetic cases. Their periods, traffic and latency differ. The counts do not estimate the probability of a slowdown on another workload.

## Protocol and independent checks

Insert `--peer-window DEPTH READY` between the [service and peer options](TWO_CLIENTS.md). For example, the contest suffix at depth four is `--service 1000000000 1 --peer-window 4 0000000000100000 --peer rr 12 10 10 0 --observe-data`. Depth runs from 1 through 8. READY repeats from edge zero and contains 1 to 32 binary digits including at least one 1. Omitting the window preserves the original single-read output.

A grant reserves a slot. Constant delay keeps peer replies in order. An empty sink queue can pass through a fresh reply. A stalled head holds its sequence and data. The sink can consume one word even on a closed memory edge. Acceptance at t releases its slot for reuse at t + 1 + gap. The gap applies per slot. Trace reset leaves the peer and arbiter history intact.

The optional `peer_sink` row records offered sequence (−1 if idle), unsigned word (zero if idle), acceptance, post-edge reservations and buffered replies. Word i has bytes A5, 00, i and 255 − i in descending significance. The Python checker reconstructs eligibility from the delivery date of read i − depth and predicts grant winners from channel histories. It checks every row, including held data, and the exact last edge. Independently, the driver sums post-edge reservations and compares the total against the sum of acceptance minus grant dates. It repeats this check for buffered replies using return dates.

A continuously eligible client may miss at most one open opportunity in a row. That condition alone cannot rule out starvation of a particular word. With depth D, latency L, return period R and sink period S, at most D − 1 older reads remain at grant. All become due by grant + L. Allow two return periods and one sink period per word. The checker enforces the conservative grant-to-accept limit L + D(2R + S), plus a separate wait of less than two request periods from first eligibility to grant.

The model shares the trace ports. It does not send matrix operands over these ports. Peer data is synthetic, with fixed latency and no out-of-order returns. These results describe software clocks and logical storage only. Physical timing, area and RTL equivalence remain unverified.
