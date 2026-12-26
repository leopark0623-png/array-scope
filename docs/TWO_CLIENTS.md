# When a faster peer delays the last trace word

A matrix accelerator and its trace reader share memory bandwidth with a second reader. Can using every available slot make the system finish later? In the example below the second reader finishes 42 clocks earlier with round robin. The last trace word leaves 42 clocks later. The matrix is ready at the same time.

[Step through both schedules](../two-clients.html) · [C++ arbiter](../src/two_clients.hpp) · [Independent checker](../verify/two_clients.py) · [Driver](../examples/two_clients.py)

![Fixed slots and round robin both publish at 132 clocks. Trace completion moves from 364 to 406 while peer completion moves from 154 to 112.](../examples/two_clients.svg)

## Reproduce the comparison

Extract the [source ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip). Open `two-clients.html` locally and step back from edge 215 to 214. Then select **Move reset to 214**. The page replays saved C++ events offline. To regenerate and check the captures use Make, a C++17 compiler, Python 3.10+ and Node.js 18+ from the project directory.

```sh
make two-clients-check
python3 -B examples/two_clients.py --case reset
python3 -B examples/two_clients.py --case earlier
python3 -B examples/two_clients.py --case clean
python3 -B examples/two_clients.py --case pressure
```

The driver prints fixed slots first. Its event rows contain edge, reset, trace issue, trace grant, peer grant, trace response, cancellation flag and peer response. Word numbers and edges start at zero. A missing word is −1. Completion counts include the final edge.

## What competes

The [previous model](PORT_PHASE.md) specifies when the trace port is available. Here the masks specify **total** physical capacity. Only trace reads and peer reads compete on these two channels. The matrix producer sees the effects indirectly when trace storage fills. Matrix operands use their existing separate path.

- The request channel opens every four clocks and the return channel every three, starting at zero. Each can serve one client per opening. The two decisions are independent.
- The synthetic peer offers its first read at edge 8. It holds its word number until grant and becomes eligible to return five clocks later. A reply must win the return port. With one outstanding read the peer can launch its next request only from the following edge. It stops after 12 replies.
- The trace reader keeps both completed slots through reset. Queued and active reads are cancelled logically but retain their physical IDs until return. Reset never withdraws a stalled request or resets the peer or either arbitration turn.
- **Fixed slots** assigns alternate openings to each client, trace first. Unused turns expire even after one client finishes. **Round robin** prefers the client that did not win the last grant, trace first. A sole eligible client wins. Idle slots leave the priority unchanged.

The coupled command accepts `--service 1000 100 --peer rr 12 8 5 0` immediately before `--observe-data`. The five peer fields are policy (`fixed` or `rr`), count (1–128), start edge (0–512), latency (1–256) and extra idle clocks after each response (0–128). Each peer sample contains offered word, request fire, eligible return word and return fire. Omitting the peer restores the single-client contract. Both two-client policies require two turn bits in the model. Round robin also inspects both clients' valid signals to reuse an idle turn. No area or critical path estimate is implied.

## Why one reset matters

The first three scenarios use a four-job signed matrix workload, two ring words, one staging word, three reader IDs, cooldown recovery, a 32-bit sink ready every fourteenth clock, a first read delay of 12 and retry delay of 103. Reader resets occur at 57, 104, 163, 179, 196 and 215 in the first case.

| Scenario | Matrix publication | Peer done | Trace drained | All done |
| --- | ---: | ---: | ---: | ---: |
| Reset at 215 | 132 → 132 | 154 → 112 | 364 → 406 | 364 → 406 |
| Reset at 214 | 132 → 132 | 154 → 112 | 364 → 364 | 364 → 364 |
| No reset | 132 → 132 | 154 → 106 | 112 → 112 | 154 → 132 |
| Single ring word | 159 → 156 | 154 → 124 | 246 → 144 | 246 → 156 |

Each arrow goes from fixed slots to round robin. Joint completion is the latest of matrix publication, trace drain (including cancelled reads) and final peer response.

With round robin, an old reply frees ID 0 at 213. The trace reader issues word 1 at 214. Reset at 215 cancels it, yet it must still take its grant at 216. The physical ID remains occupied through 321. The next attempt uses ID 2 at 268. With fixed slots ID 0 returns at 216 and the reader issues at 217, safely after reset. Moving only the reset to 214 suppresses the premature issue and removes the loss. Increasing the stream to 28 reads keeps the peer active across the reset and reproduces the same 364 versus 406 finish.

The single-word case uses no staging, two trace IDs, eager recovery, 18 and 79 clock delays, an 8-bit sink ready every third clock and resets at 68, 134 and 148. A full ring can stall matrix progress. With round robin the trace finishes at 144 clocks and matrix publication becomes the last event at 156.

## Phase sensitivity

The [sweep](../examples/two_clients.py) varies four request phases, three return phases and peer starts from 8 to 15 inclusive for each scenario. A phase shifts the first opening. Each policy starts with trace priority. Differences below are round robin minus fixed slots in elapsed clocks.

| Scenario | Earlier | Tied | Later | Range |
| --- | ---: | ---: | ---: | ---: |
| Reset at 215 | 32 | 40 | 24 | −14 to +56 |
| Reset at 214 | 32 | 48 | 16 | −14 to +56 |
| No reset | 96 | 0 | 0 | −36 to −16 |
| Single ring word | 96 | 0 | 0 | −183 to −6 |

These are selected synthetic cases. The comparison holds bandwidth and input work fixed within each pair. Timing can change how many cancelled transactions must drain.

## Checks and limits

The Python reference rebuilds the queue from issues, predicts service dates and selects winners from slot indices or the last successful grant. The existing sequence and epoch checker then checks issues against those windows. The peer's offers and responses are reconstructed from its start time and completed transfers. The [tests](../tests/test_two_clients.py) cover simultaneous contenders on both channels, mixed matrix shapes, held requests through reset, a peer outliving the matrix, invalid arguments and deliberately corrupted samples.

On either channel a continuously eligible client can miss at most one open opportunity. Fixed slots alternate. In round robin, losing a contested slot gives that client priority at the next opening. This bounds access for the client at the front of a queue. It does not bound all reads behind it or guarantee completion during endless resets. The peer uses one outstanding timing token without a data memory. All results are software simulations. RTL comparison, synthesis and physical timing remain open.
