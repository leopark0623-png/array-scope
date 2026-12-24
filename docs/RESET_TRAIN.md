# Two resets can bring back an old write

[ArrayScope](../README.md) · [Response diagram](../examples/reset_order.svg) · [Reproduction script](../examples/reset_train.py)

A controller can abandon a calculation while its memory requests are still in flight. If a one-bit generation number changes on each reset, two resets restore the original number. An old request can then look current. This experiment compares a sticky cancellation bit per pending request with a deliberately faulty one-bit generation comparison.

![Order of stores and reloads with sticky cancellation and a toggled bit](../examples/reset_order.svg)

## Reproduce the failure

From the project directory with Make, Python 3 and a C++17 compiler, run the following commands.

```sh
make reset-check
printf '1 3 1 1 18 1 1 1 12,13 1 -7 9 2 4 6 -8\n' | build/split-k --posted global 2 1,1,20,1,1,1,1,1 1
```

The first command builds a temporary faulty executable, regenerates the diagram in memory, checks the saved SVG, runs the two-reset sweep and executes the [boundary tests](../tests/test_reset_train.py). The second prints the safe trace. Use `python3 -B examples/reset_train.py --write-svg` to regenerate the image on disk.

### Read the trace

The signed dot product is (−7 × 4) + (9 × 6) + (2 × −8) = **10**. With depth one, two input bytes and two eight-byte transaction slots consume the entire 18-byte data budget. Each intermediate result spills to address zero. Only the third request takes 20 clocks. All other requests take one. All readiness masks are high.

1. At clock 11 the original attempt issues W2 with the two-term prefix 26. The memory will finish at 31. Clocks 12 and 13 reset the controller.
2. At 18 the replay wants to write the first term −28. Global ordering blocks new writes while a cancelled store is outstanding. The safe trace records H with reason 3. The faulty build has toggled the old entry back to current and grants W3.
3. In the faulty trace W3 finishes at 19 and W2 overwrites it at 31. The reload returns 26. Adding the two remaining products gives **64 in 43 clocks**. In the safe trace W2 finishes first, then W3 completes at 33. The reload returns −28 and the result is **10 in 47 clocks**.

Deleting either reset makes the two traces agree. The fault exists only in the temporary build. With one sticky bit per slot, cancelling an already cancelled request is idempotent. An accepted write still reaches memory, so the ordering rule must also protect the address. A global generation counter would need a bound on live request age across resets or a guard against reusing an active generation. The payload budget excludes control logic and tags.

## Schedule and recovery contract

The [split-K input](SPLIT_K.md) accepts −1, a single clock or up to 256 strictly increasing comma-separated decimal clocks from 0 through 100000000. In Python pass an integer or sequence as `reset`. Clocks are absolute and zero-based. Every sampled reset consumes an X edge, including consecutive pulses. Publication ends the run, so later pulses have no effect.

- Reset wins over issue, acceptance and retirement. It clears tentative output and replays immutable inputs. The latency sequence keeps its place and masks retain their absolute phases.
- A queued panel drain keeps unreturned requests across additional resets. A [shared response lane](RETURN_LANE.md) releases its selection on X and resets round-robin preference to the panel.
- A [blocking port](SPILL.md) preserves its abandoned request through subsequent resets. Drain waits before restarting. Fence can overlap replay with the old request and must wait before the next spill. The summary reports the last abandoned completion.
- The [posted port](POSTED.md) invalidates the retained pair and marks every pending entry stale on each X. Cancelled reads cannot satisfy a new load. The two-generation test issues a write at 8 and another at 16, separated by reset at 9. After reset at 17 both are pending. They retire in reverse order at 64 and 68 on different addresses.

## Independent checks

The C++ clock consumes an ordered list. The Python [calendar](../verify/posted.py) counts resets before issue and completion by binary search and skips blocked service dates. The [history checker](../verify/recovery_history.py) reconstructs address ownership, generation, committed values and reloads from the trace alone. It flags the faulty grant at 18, before the incorrect write becomes visible.

For every first pulse in the clean run, the driver places the second at every later clock up to the end of the single-reset replay. This includes clocks beyond the original completion. The driver checks each prefix before the second pulse, then compares the full trace, counters and result with the independent reference.

| Configuration | Reset pairs |
|---|---:|
| Global posted writes | 1,016 |
| Retained pair with shared round-robin responses | 962 |
| Blocking port with fence | 1,990 |
| Blocking port with drain | 2,080 |

All **6,048 pairs** passed across 474,332 modeled clocks. In 251 pairs the second pulse interrupts a panel drain or blocking fence. Coverage is exhaustive only for these four configurations and two sampled pulses on the stated dot product. Longer trains and other shapes have directed tests. Replays use the same operands. [Job replacement](JOB_SWITCH.md) changes operands while responses are pending. RTL equivalence and physical timing remain open.
