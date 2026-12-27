# A bad offer can leave the right answer

Two reads share a return port with a matrix trace reader. When the port is closed, a valid response must stay on the bus until it transfers. A final matrix comparison and even a list of every word accepted by the consumer can both miss a violation.

[Open the inspector](../peer-audit.html) · [C++ selector](../src/two_clients.hpp) · [Python ledger](../verify/two_clients.py) · [Browser checker](../examples/peer_audit-check.js) · [Tests](../tests/test_peer_audit.py)

![The port is closed on edges 2 and 3. The recorded offer switches from P1 to P0.](../examples/peer_audit.svg)

For missing or extra requests, [check the producer schedule and reset probe](ISSUE_PLAN.md). The same inspector supports both formats.

## Try it offline

Extract the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip) and open `peer-audit.html`. Step back from edge 3 to 2. Both sides show P1. Step forward and inspect `return_id` and `return_fire`. Save the four-edge prefix and open it again. Select the original build to see the subsequent transfers. No server is required.

From the project directory with Python 3.10+, run the same check on the bundled capture. Choose an unused output filename.

```sh
python3 examples/peer_audit.py --export tinyFault > tiny-fault.csv
python3 examples/peer_audit.py --check tiny-fault.csv --prefix prefix.csv
python3 examples/peer_audit.py --check prefix.csv
```

Both checks should exit **1** and report `{"status": "mismatch", "edge": 3, "changes": {"return_id": [1, 0]}}`. The pair gives expected then observed. Exit 0 means the full port history matches and drains, 2 means a file, input or usage error, and 3 means a matching but incomplete prefix. Only a mismatch creates a prefix. The Python writer refuses to replace an existing file.

## Why edge 3?

The [driver](../examples/peer_audit.py) compiles a second C++ build in a temporary directory. It removes the rule that keeps the selected response while stalled. This is a controlled fault injection. The original selector keeps that rule.

| Event | Original | Lock removed |
| --- | --- | --- |
| P0 and P1 granted | 0 and 1 | 0 and 1 |
| Edge 2, P1 ready | P1 held | P1 held |
| Edge 3, P0 also ready | P1 held | P0 replaces P1 |
| Return transfers at 5 and 15 | P1 then P0 | P0 then P1 |
| Consumer accepts at 15 and 31 | P0 then P1 | P0 then P1 |

The [oldest-ready policy](PEER_ORDER.md) chooses a lower sequence number only when a fresh selection is allowed. The consumer cannot accept before edge 15. By then both words are available in either build. The driver checks identical accepted words and dates, matrix results and coupled trace rows for this short case. The faulty port history is still observable at edge 3.

| Capture pair | Rows per run | First different edge | Expected / observed | Replay rows |
| --- | ---: | ---: | --- | ---: |
| tiny, tinyFault | 96 | 3 | P1 / P0 | 4 |
| burst, burstFault | 411 | 53 | P2 / P0 | 54 |

The longer synthetic case has 20 reads, four slots and trace resets at 68, 134 and 148. Its first mismatch precedes the resets. Both witnesses are the shortest **leading** segments that include the differing sample. They retain every earlier edge and do not minimize the input workload.

## Capture contract

AS1 is an unquoted ASCII CSV subset. Use LF or CRLF, at most one final newline, a 1 MiB file limit and 1 to 8192 samples. Use decimal integers without padding, spaces or a plus sign. The first two lines of the short example are

```csv
AS1,full,96,rr,2,0,0,2,0000000000000001,oldest,3/1,1,10000,3,7
edge,issue,tag,request_tag,request_id,trace_grant,queued,due,peer_id,peer_grant,return_id,return_fire,trace_reply,reply_tag,sink_id,word,accepted,live,buffered
```

The header gives version, extent (`full` or `prefix`), row count, arbitration (`rr` or `fixed`), peer read count (1–128), start (0–512), slot cooldown (0–128), depth (1–8), sink-ready mask, [order](PEER_ORDER.md), slash-separated delay pattern, request and return masks, then first and retry trace latencies. Masks repeat from edge zero, contain 1–32 bits and must open at least once. The 1–32 peer delays repeat by read ID. All latencies are 1–256 clocks.

Edges are consecutive from zero. Inputs are the trace issue ID (0–8191) and tag (0–3), both −1 when idle. A tag must be free before issue. Each of the 16 base observations admits −1 or any unsigned 32-bit value so that even an incorrect flag or ID can be diagnosed. Expected IDs and tags use −1 for absence, flags use 0 or 1.

- The request tag and ID identify the trace queue front after issue. The next three fields are trace request grant, queue size and number of mature trace replies before service.
- Peer request ID and grant precede the offered return ID and its transfer flag. The next two fields identify a transferred trace reply.
- Sink ID, word (zero when idle) and acceptance include same-edge forwarding. The live and buffered counts include the optional output word after the edge. See the [slot protocol](PEER_WINDOW.md).

For an ordered peer with an output register, set the order field to `buffered` and include the [three mandatory storage probes](STORAGE_AUDIT.md) after the base observations. Place any AS2 reset bit last.

The [Python reader](../verify/peer_audit.py) checks framing for the entire file first. The ledger predicts from the input stream and configuration using event dates and heaps. The browser independently walks outstanding records. Neither updates its state from observed grants. Both stop after reporting every differing field at the first bad edge. Tag use is checked only up to that point. A matching full capture must finish the peer reads and drain outstanding trace requests.

## Regression and limits

Run `make peer-audit-check` with Make, C++17, Python 3.10+ and Node 18+. It rebuilds the captures, checks the saved data and exercises the viewer with a simulated DOM. To refresh the fixtures deliberately, use `python3 -B examples/peer_audit.py --write` followed by `node tests/peer_audit.cjs --write`.

Tests change each of 96 × 16 observations individually, compare both checkers on 48 configurations and their altered copies, and cover malformed framing, busy tags, incomplete drain, the 8192-edge boundary and simultaneous differences. These are synthetic software results. A disagreement can also come from bad instrumentation or a wrong header. AS1 treats issues as inputs. It cannot establish that the producer issued every intended request, validate reset timing or prove matrix arithmetic. The prefix reproduces the checker result without running the producer. RTL and physical measurements remain outside this experiment.
