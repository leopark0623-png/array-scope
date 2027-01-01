# Can a blocked input predict a future collision?

An output collector can prepare the next write while the sink holds the current one. Starting early sometimes costs the input channel its next slot on a shared bus. A local guard tries to avoid that collision. It succeeds on the [two-tile example](PACK_AHEAD.md), yet it can lose to both alternatives on four tiles.

[Download the ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip), extract it and open [the replay](../guarded.html). Start at clock 83. Select **Next denial** twice and then move to 104. Switch to independent channels to keep both ready patterns while removing contention.

## The same input loses three times

The [chain example](../examples/guarded.py) multiplies a 2 × 2 matrix by a 2 × 7 matrix on a 2 × 2 mesh. It uses a two-byte bus, Stripe banks, reuse of split words and a one-clock response pipeline. Input opportunities repeat as `0000001` and output opportunities as `10110`, starting at clock zero. A ready output wins simultaneous requests. The input and output share a transfer slot, while the collector reads internal banks separately.

| Collection | Last write of tile 0 | Last input | Commit included | Denied input clocks |
|---|---:|---:|---:|---|
| Baseline | 52 | 83 | 115 | 62 |
| Eager | 47 | 76 | 102 | 55, 62 |
| Guarded | 48 | 104 | 117 | 55, 62, 83, 90, 97 |

Guarding moves the end of tile 0 one clock past the eager schedule. The next tiles now encounter different parts of both ready patterns. On tile 2, writes at byte offsets 0, 8 and 14 take three consecutive input opportunities. The same two bytes of panel B for tile 3 remain valid until clock 104. Even the final write at 97 can win because the guard only delays collection. It cannot change arbitration after the offer becomes valid.

Counting collisions can be misleading. The fastest schedule loses two slots, while the baseline loses one. Where the remaining work overlaps a stall determines how much reaches the commit clock.

## Implementation and cost

Use `--pack-ahead guarded` instead of `--pack-ahead 1` with `--bank-timing pipeline`. Omitting lookahead preserves the baseline. The [C++ controller](../src/stream.hpp) defers the start of the next collection if all of the following hold at the beginning of the clock.

- Output has priority on a shared bus.
- Both a held output and an input blocked on the preceding clock are present.
- No response is due.

Newly offered input does not count as previously blocked. Once a batch starts, outstanding reads must return and the pipeline may issue the next group on the same edge. In the pending example the input stalls again at 297. Two words return at 298, one more arrives at 299, and the older write fires at 300. Reset at 298 instead cancels those responses. The guard reuses existing validity and pending state with no added data buffer. It introduces a control dependency on those signals. Timing closure and physical area remain unmeasured.

## Paired comparisons

Each row uses seven one-hot input phases crossed with all 31 nonempty five-bit output masks. Counts are faster / equal / slower than baseline, in clocks through commit.

| Job | Arbitration | Eager | Guarded |
|---|---|---:|---:|
| Two tiles | Output priority | 63 / 133 / 21 | 49 / 168 / 0 |
| Four tiles | Output priority | 63 / 133 / 21 | 63 / 140 / 14 |
| Two tiles | Independent | 77 / 140 / 0 | 77 / 140 / 0 |
| Four tiles | Independent | 84 / 133 / 0 | 84 / 133 / 0 |

On four tiles with priority, guarding is slower than baseline in seven cases where eager ties or wins. It also beats both alternatives in seven cases. On independent channels the two lookahead traces match in full. These are deterministic synthetic comparisons. The four-tile job also changes the matrix dimensions and transfer width, so the difference between rows cannot be attributed solely to tile count.

## Verification

Run `make guarded-check` from the project root with a C++17 compiler, Python 3, Make and Node.js. Use `python3 -B tests/guard_sweep.py --write` to regenerate the offline data.

- The [calendar](../tests/test_stream.py) counts whole input beats that fit the stage. It scans eligible slots up to the preceding write acceptance and subtracts slots taken by writes. This determines when the next batch may start without querying controller state.
- The [pin checker](../tests/pin_reference.py) reconstructs collection from that calendar, including a carried word requiring zero fresh reads. It checks responses, held bytes, routes, PE pins, stores and the final matrix.
- The [tests](../tests/test_guarded.py) cover reset on every edge of three jobs, responses in flight, 400 seeded jobs, 80 independent-channel controls and invalid settings. Bypassing the guard before reset at 55 leaves the final matrix intact. The checker detects the extra pending read at 54.
- The [sweep](../tests/guard_sweep.py) compares 2,604 C++ runs and checks the embedded traces. The [UI test](../tests/guarded.cjs) visits 1,618 clock positions in a simulated DOM. Browser rendering and external RTL comparison remain open.

[Back to ArrayScope](../README.md)
