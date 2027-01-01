# One lost opportunity per request

A pending matrix input can miss three consecutive service opportunities under [output priority](GUARDED.md). The fair policy adds one logical bit to the shared bus. Once either channel loses an eligible slot, the same request wins its next opportunity if it remains valid and no reset intervenes.

[Download the project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip), extract it and open the [offline bus replay](../fair-bus.html). Select **Repeated denial** and compare clocks 55 and 62. Then select **Slower with fairness** to see the cost.

## A read wins and a write waits

The [four-tile example](../examples/guarded.py) multiplies a 2 × 2 matrix by a 2 × 7 matrix. Both policies use the same 2 × 2 mesh, two-byte bus, guarded collector and one-clock Stripe banks. Input readiness repeats as `0000001` and output readiness as `10110`, beginning at clock zero. Each channel can have one pending offer.

| Clock | Output priority | Fair arbitration |
|---:|---|---|
| 55 | Write C1+0, deny B2+0 | Same write, reserve next read slot |
| 57 | Write C1+2 | Same write while the input is ineligible |
| 62 | Write C1+6, deny B2+0 again | Read B2+0, keep C1+6 valid |
| 63 | Start gathering the next output | Write the held C1+6 |
| 69 | Read B2+0 | Read B2+2 |
| Last input | 104 | 76 |
| Clocks through commit | 117 | 105 |

B2+0 identifies panel B for tile 2 at byte offset 0. The earlier input shifts the next tile relative to both masks. The full job saves 12 clocks even though its last input moves 28 clocks earlier.

## Arbitration contract

Use `--pin-bus fair` on the replacement pin probe with `--replace 1`. Existing `priority` and `parallel` modes retain their behavior. The [controller](../src/stream.hpp) treats the input and output masks as raw opportunities. A trace entry's `ready` records the effective grant for a valid offer. With fair arbitration, concurrent input records include `owed` before the decision and `contended` if an eligible input lost that clock.

- The [arbiter](../src/stream_pins.hpp) starts clear. An eligible write wins a simultaneous request and sets the bit. A read alone succeeds and clears it.
- With the bit set, the source must keep the input valid and unchanged. Writes can still use clocks where the input is ineligible. The next eligible input wins and clears the bit.
- A displaced write can lose only once. Setting the bit again requires a successful write, so the displaced write must win its next eligible slot.
- When the last write fires, the remaining input drains without competition. Reset cancels both offers and the reservation. The replacement job begins with a fresh arbiter while the masks keep their absolute phase.

The bound counts eligible opportunities. No progress follows if a receiver stops offering slots. For a nonempty repeating mask with largest gap G between successive ones, an uninterrupted held request is served within at most 2G clocks counting from the first valid clock inclusively. There is no bound here on time before an offer is issued or on total job speedup.

## Costs and counterexample

Each job uses seven input phases and all 31 nonempty five-bit output masks. The [sweep](../tests/fair_sweep.py) compares fair arbitration against output priority with all other settings fixed within each pair.

| Job | Faster | Equal | Slower | Worst input losses per offer, priority → fair | Worst output losses, priority → fair |
|---|---:|---:|---:|---:|---:|
| Two tiles | 7 | 210 | 0 | 2 → 1 | 0 → 1 |
| Four tiles | 63 | 147 | 7 | 3 → 1 | 0 → 1 |

On four tiles with input mask `1000000` and output mask `01010`, the fair read at clock 63 moves C1+8 to 66. Tile 1's final write moves from 71 to 73. Completion rises from 113 to 115 clocks. With the same input mask and output mask `10110`, completion falls from 132 to 104. These finite synthetic results describe phase sensitivity. The extra bit and grant logic have no measured area, timing or power figures.

## Reproduce

Run `make fair-check` with a C++17 compiler, Make, Python 3 and Node.js from the project directory. To refresh the offline data, run `python3 -B tests/fair_replay.py --write`.

- The [state explorer](../tests/fair_states.cpp) drives the C++ arbitration helper with all legal combinations of valid and slot signals under stable valid. Two monitors track idle, waiting and previously denied offers. It visits eight reachable combined states and 60 transitions. This covers the arbitration rule in isolation. Payload, reset and integration need separate tests.
- The [calendar](../tests/test_stream.py) counts earlier read slots minus those taken by writes. For each collision it reserves the next eligible read clock before placing subsequent writes. The [checker](../tests/pin_reference.py) compares offers, PE pins, bank responses, byte routes, accepted stores and final data. A separate monitor checks grant exclusivity, unchanged stalled payloads and lost opportunities directly from raw masks.
- The [regression](../tests/test_fair_bus.py) includes 480 seeded jobs, reset at every edge of three jobs, final-write drain, invalid options and an intentionally corrupted reservation. Replaying the priority trace against the fair bound exposes the second loss at 62.
- The [replay test](../tests/fair_bus.cjs) checks 364 clock positions and collision jumps using a simulated DOM. Browser rendering, RTL simulation and physical implementation remain open.

[Back to ArrayScope](../README.md)
