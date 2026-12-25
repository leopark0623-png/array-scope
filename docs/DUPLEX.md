# When the right answer hides a broken request

[ArrayScope](../README.md) · [Offline replay](../duplex.html) · [Earlier return-only search](ADVERSARY.md)

Both builds publish **−16,256 at clock 16**. One switches tags while a request is stalled. A test that checks the product and its delivery time accepts both builds. Comparing offers on every edge catches the injected fault at clock 6.

![Word B changes tag on the acceptance edge only in the deliberately faulty build](../examples/duplex.svg)

## Reproduce it

Extract the project ZIP. Open `duplex.html` locally and select **Show the held request at 5**. Advance one clock. The replay controls use verified traces. The red cell in the comparison above them comes from a disposable C++ build.

Run from the project root with Make, C++17, Python 3.10+ and Node.js 18+.

```sh
make duplex-check
python3 -B examples/duplex.py --case 4 2 1 3 2 0
python3 -B examples/duplex.py --sweep
```

The case arguments are delays A and B (1–5), first reset (1–4), second reset (1–4 later), gap G (2–4) and feedback timeout (0–5, zero selects eager issue). The driver prints earliest and latest witnesses and their cyclic masks. It rejects witnesses that cannot fit the executable's 32-bit calendars. The sweep uses a smaller domain in which every witness fits.

## A reservation survives a stall

An accepted read occupies a tag until the return handshake. Before acceptance, the controller must keep the offered tag and word stable. Reset cancels a pending offer, while accepted requests keep their tags. A reply cannot release a tag for a new offer on the same edge.

The example starts with a 1×2 by 2×2 job. Resets at 2 and 3 select scalar replacements. Each descriptor word takes one clock to become eligible for return. Read and reply opportunities alternate, with a read at zero.

- At 1, B is waiting on tag 1 when the reply for A frees tag 0. Reset at 2 cancels B, so it creates no outstanding transaction.
- At 5, the same stall occurs on the final job. This time the next edge accepts B. Tag 1 must survive through clock 6.
- [The fault test](../examples/duplex_demo.py) copies the C++ sources to a temporary directory and removes the guard against choosing a new tag on a held offer. The faulty build takes tag 0 at 6. The [descriptor audit](../verify/descriptor.py) and [state transition check](../examples/duplex.py) independently reject that edge. The production controller is unchanged.

## A tighter deadline at the cost of best-case speed

Each direction gets at least one opportunity in every G consecutive clocks, including idle and reset clocks. An opportunity can go unused. The schedules are external inputs. They do not model a demand-driven arbiter.

| Contract | Allowed grant pairs | Recovery at G=2 | Recovery at G=3 |
|---|---|---:|---:|
| Separate ports | Both, read, reply or idle | 10–17 | 10–23 |
| Shared port | Read, reply or idle | 13–14 | 11–23 |
| Reserved slots | Read or reply | 13–14 | 11–23 |

Recovery counts clocks after the last reset through publication. With G=2, a shared port must alternate to satisfy both directions. Only the starting phase remains free. A 14-clock deadline therefore holds for either phase. Separate ports permit an earlier result and also admit schedules that miss the deadline. An independent pair of grants can always reproduce the serialized calendar, so this comparison cannot establish a physical speed advantage for sharing.

With only **one grant per clock in total**, consecutive read slots can starve replies indefinitely. Run `python3 -B examples/duplex.py` for finite examples. Repeating one read then one reply takes 13 recovery clocks. Repeating 31 reads then one reply takes 131. Both calendars allocate every slot. The latter violates the two-clock reply guarantee.

## Search and evidence

[The search](../verify/duplex.py) tries legal grant pairs on each clock. It merges prefixes only when the clock, outstanding requests, pending offer, word count, feedback timer, both denial counters and execution phase agree. When both directions would need the next slot, a shared port cannot continue. The search discards that state. The short reset windows prevent an earlier job from reaching operand reads.

After the last reset there can be at most two old replies, two new requests, two new replies, one activation and two operand loads. Charging each request and load G clocks, each reply its maximum delay plus G, and the full feedback timeout gives a conservative stopping bound. If work remains, the search fails. The last operand load fixes publication four clocks later because the mesh, merge, output and receiver are ready.

A witness ends on a read. A separate port can append a simultaneous grant to close the period. A shared port can append a reply and, if necessary, a read to match the first direction needed across the wrap. The driver checks both cyclic gaps before running C++. For each attainable publication clock it compares one complete witness against the executable, the Python reference and the edge checks.

| G | Configurations | C++ replays | Shared lowers maximum | Shared raises minimum | Longest mask |
|---|---:|---:|---:|---:|---:|
| 2 | 144 | 1,716 | 133 | 144 | 23 |
| 3 | 144 | 5,508 | 122 | 104 | 30 |

Each row crosses both word delays from 1 to 4 with first reset and reset spacing from 1 to 3. The sweep uses eager issue. Across this grid, allowing shared idle slots never changed the set of publication times relative to reserved slots. [Regression tests](../tests/test_duplex.py) also exercise feedback, cyclic boundaries, corrupt offers and infeasible grants. The two serialized phases at G=2 are checked directly. A separate test enumerates five-clock periodic calendars at G=3 without using the search to generate them.

These are synthetic software results with two physical tags, no spills and scalar recovery. The search does not cover arbitrary reset spacing, more tags, hardware area or measured throughput. The deliberate fault is confined to the test. Regenerate the example data with `python3 -B examples/duplex_demo.py --write` and `node tests/duplex.cjs --write`, then run `make duplex-check`.
