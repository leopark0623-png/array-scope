# Can a duplicate arrive before the next original?

An INT8 matrix engine may have to ignore an old response while another read is still in flight. ArrayScope injects two duplicate replies to exercise its receiver. In the [previous experiment](REPLAY_SIZE.md) the injector waited for two transfers before preparing either copy. A long read could consume the entire lifetime of the first ID.

The new `rolling` option arms each copy on its own original transfer. At a fixed lifetime of 20 clocks, both parity transports completed in **22,320 of 22,320** synthetic pairs, up from **14,101**. The sender can still delay useful work. Over the common cohort, summed publication times increased by 6,933 clocks.

![Port collision at clock 17](../examples/rolling.svg)

## Reproduce the conflict

Extract the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip) and open [rolling.html](../rolling.html) locally. Keep the adjacent examples folder. Choose **Port collision** and step from 17 through 19. The two panels show the unmodified C++ event lines for each clock. The slider replays recorded runs and does no scheduling.

From the project directory with C++17, Python 3.10+ and Node.js installed, run

```sh
make build/watch
printf '2 10 1011 0 1 pool double 20 1 11 1 rolling 1 2 extra 9 mesh shift 0 fifo 1 2 shape 1 2 1 0\n' | build/watch --packed --slow-read 1
python3 -B -m unittest discover -s tests -p test_rolling.py
python3 -B examples/rolling.py --check
node tests/rolling.cjs
make rolling
```

Change `rolling` to `greedy` for the control. The short check regenerates ten traces in memory and checks the saved panel partitions. The last command also reruns all four panels and compares the [counts](../examples/rolling_panel.json). No hardware is required.

| Packed case | Greedy | Rolling |
| --- | --- | --- |
| Slow read 1, delay 61, always ready | Originals at 6 and 68. First deadline at 26. Stops as unproven even with a lifetime of 64. | Copies transfer at 17 and 69. Result in 71 clocks with lifetime 20. |
| Delay 10, repeating READY 1011 | At 17 the second original owns the port. It transfers at 18. Result in 21 clocks. | The first copy owns the port at 17 and transfers at 18. The second original transfers at 19. Result in 22 clocks. |
| Delay 2, always ready | Result in 12 clocks. Final copy at 17. | Result in 12 clocks. Copies at 17 and 18. |

Indices start at zero. The signed dot product is (−126 × 125) + (−89 × 106) = −25,184. The last row distinguishes publication from the end of observation. Two more examples hold a copy or an original across reset. The sender must preserve the packet until transfer even when reset cancels the underlying read.

## Why the bound works

Let A and B denote the first two original transfers, including cancelled transfers. Their minimum copy delays are a and b. Each copy must first appear by its own original clock plus H. An offer already on the wire may remain held beyond its deadline. Allow S low READY samples per packet during service and R reset edges shared across pending intervals.

The port handles at most one transfer per clock. [The sender](../src/wire.hpp) always serves A before B. A completed copy stays complete when B arms. Before the next copy is eligible, the port can lend a turn to an original only if a worst-case hold still leaves time for every armed copy. An existing lock takes precedence. Selection never reads the current READY bit or the future reset calendar.

A sufficient admission rule for this order is

```text
H >= max(a, b, max(1, a - 1) + S + 1) + R
```

1. A alone can first appear by age a + R. The same isolated bound applies to B if A has finished.
2. If both are pending when B transfers, at least one clock has elapsed since A. Ignoring resets, the next opportunity for A is at most max(1, a − 1) clocks after B. A can then hold for S low samples. B needs the following edge and must also wait for its own release.
3. Charge the remaining resets once across that sequence. Each extra original must pass the same deadline check with its own S low samples and a transfer included. A reset pauses a lock without clearing its stall count.

For a = 11, b = 1, S = 1 and R = 2 the rule admits H = 14 and rejects 13. This is conservative for some spacings. The [Python checker](../verify/share.py) explores allowed stalls and resets when considering a loan. It checks back-to-back admission using the [finite game](../verify/guarantee.py). The [tests](../tests/test_rolling.py) vary 72 service contracts and exercise 600 reset-phase runs at H = 14, plus explicit errors for excessive stalls, reset count and late reset.

## What changed across the panel

Each of 5,580 [seeded configurations](../examples/origin_sweep.py) runs with slow read 0 or 1 and READY 1 or 1011. Each pair carries parity on separate wires and then in the data packet. Resets occur at 0 and 1. The [experiment](../examples/rolling_panel.py) checks the greedy trace up to refusal or completion. For rolling, it checks the event schedule, ingress records, signed source bytes, reconstructed products and first-offer ages across 6,468,690 sideband and 7,229,367 packed clocks, including tails.

| Slow read | READY | Greedy pairs completed | Rolling pairs completed | Previously needed H > 64 |
| --- | --- | ---: | ---: | ---: |
| 0 | 1 | 3,351 | 5,580 | 27 |
| 0 | 1011 | 3,350 | 5,580 | 32 |
| 1 | 1 | 3,705 | 5,580 | 173 |
| 1 | 1011 | 3,695 | 5,580 | 180 |

Across 44,640 rolling runs, the first copy transferred before B in 18,772 runs. B arrived one clock later than in the control in 442 runs. The largest observed age at first offer was 12. The panel does not exhaust the service contract.

Compare publication times only where both transports completed under both policies. Of 28,202 runs, 22,922 tied, 4,800 took longer and 480 finished sooner. The totals were 8,519,159 and 8,526,092 clocks for greedy and rolling respectively. This comparison changes both arming and priority. It cannot attribute every delay to earlier arming. A refused run has no publication time.

This is a software test source for two injected copies, with bounded stalls and resets. The result gives no general throughput guarantee, RTL timing, silicon area or physical measurements.
