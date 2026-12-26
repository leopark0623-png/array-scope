# When does a narrower trace link finish first?

A four-job matrix run produces four 32-bit installation records. A slow receiver can hold a ring slot long enough to stop the next installation. How much does reducing the link width cost, and can a reset change the ranking?

[Offline comparison](../trace-reader.html#trace-link) · [C++ clock model](../src/coupled.hpp) · [Independent byte receiver](../verify/trace_link.py) · [Tests](../tests/test_trace_link.py)

![The 8-bit path usually finishes later. A reset at edge 87 reverses the ranking.](../examples/trace_link.svg)

## Try the one-clock reversal

Download the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip), extract it and open `trace-reader.html` locally. Select **Transfer width** and **Avoid a retry**. Move the reset slider one step left and right. **Drop three bytes** switches to a slower sink. The page uses precomputed traces and shows the command for the selected input.

From the project directory with Make, C++17, Python 3.10+ and Node.js 18+, run

```sh
make trace-link-check
python3 -B examples/trace_link.py --case 1 12 1 87
python3 -B examples/trace_link.py --case 1 12 8 55
python3 -B examples/trace_link.py --case 1 12 8 -1
```

Arguments give ring words, initial read latency, sink period and reset edge (−1 disables reset). The [driver](../examples/trace_link.py) prints issues, deliveries and accepted parts for all three widths. Edges are zero-based. Elapsed times count clocks through the final edge.

| Reset edge | 32-bit joint | 16-bit joint | 8-bit joint | Matrix clocks at 32 / 16 / 8 bits |
| ---: | ---: | ---: | ---: | ---: |
| 86 | 132 | 132 | 133 | 132 / 132 / 133 |
| 87 | 154 | 155 | 133 | 132 / 132 / 133 |
| 88 | 155 | 156 | 158 | 132 / 132 / 133 |

With one ring word, 12 clocks per initial read and an always-ready sink, the 32-bit path issues its last read at edge 86. Reset at 87 cancels it. The stale reply arrives at 98 and the retry issued at 88 takes 64 clocks. The sink accepts the record at 153.

At 8 bits a single producer stall shifts the final append to 87. Reader reset permits the append and suppresses issue. The request at 88 is now a first attempt. Its final byte transfers at 104. The matrix is one clock later, yet the whole run finishes 21 clocks sooner. Moving reset to 86 suppresses both initial issues. Moving it to 88 cancels both.

## Transfer contract

- Use `--sink-bits 8`, `16` or `32` just before `--observe-data` on `build/coupled`. Omitting the option keeps the original word interface and JSON schema. Explicit 32-bit mode adds observations and preserves all earlier fields.
- Each row of `beats` aligns with the same row of `coupled` and contains part index, unsigned data, final-part flag and transfer flag. Idle is `[-1,0,0,0]`. A zero data byte is valid when the index is nonnegative. Parts leave least significant first. The final-part flag marks a word boundary. Bit 31 of the packed word marks the end of the job stream.
- A valid part stays stable until ready or reset. Only the accepted final part releases the response slot and ring address. A waiting producer may append on that edge. Read replies still occupy one full word and the memory reply lane is unchanged.
- Synchronous reset has priority over ready. Reader and receiver both discard the partial transfer. Completed records remain committed. The next attempt starts at part zero. Exactly-once delivery applies to complete words. A consumer with irreversible per-byte side effects would need a different contract.

**Example.** With period eight and reset at 55, the sink accepts hex bytes `82 00 10` at edges 31, 39 and 47. The last byte is held through 54. At 55 reset wins and three bytes are discarded. Replay transfers `82 00 10 01` at 127, 135, 143 and 151. The second record can claim the address at 151. The sink accepts 19 bytes for 16 bytes of complete records.

## Measurements from the model

The [signed workload](../examples/trace_budget.py) uses two read IDs, two live response credits, Eager admission, no staging and 64-clock retries. Each comparison fixes ring capacity (one or two words), first read (12 or 24 clocks), ready period (1, 4 or 8, ready on its last edge) and reset (none or one at 12 through 112). This gives 1,224 matched inputs and 3,672 runs. Joint time includes matrix publication, trace delivery and draining outstanding replies.

| Width vs 32 bits | Joint faster / tied / slower | Matrix faster / tied / slower | Inputs discarding partial bytes |
| --- | ---: | ---: | ---: |
| 16 | 3 / 149 / 1,072 | 0 / 373 / 851 | 170 |
| 8 | 1 / 57 / 1,166 | 0 / 195 / 1,029 | 400 |

Without reset, one ring word, first latency 12 and ready every eight clocks, producer stalls rise from 2 to 10 to 49 as width falls from 32 to 16 to 8 bits. Matrix time rises from 134 to 142 to 181 clocks. The rare reversal above depends on the reset phase. These counts describe a fixed grid and have no workload probability attached.

## Verification and limits

The [issue ledger](../verify/trace_reader.py) counts successful transfers per reset epoch. A separate receiver compares presented parts with immutable expected bytes, reassembles accepted data and checks the release count on every clock. The [no-reset calendar](../verify/trace_budget.py) jumps to successive ready dates to predict complete-word delivery. Negative tests corrupt data during stalls, boundary flags, index, transfer, release and trace length. Mixed-shape tests include consecutive resets, staging and all four recovery rules.

The transmitter reuses the existing response word. It needs 0, 1 or 2 logical part-index bits at widths 32, 16 or 8 plus selection logic. A receiver deferring all side effects must retain up to 0, 2 or 3 partial bytes respectively. These are functional requirements. Timing, area, wiring and clock frequency have not been synthesized or measured. All endpoints use one clock and a shared reader reset.
