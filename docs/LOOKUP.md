# Can the lookup finish before reset?

[Compare five schedules offline](../lookup.html) · [C++ controller](../src/stream.hpp) · [Wait search](../examples/joint.py) · [Matched replay](../examples/lookup.py)

The previous [prefetch experiment](PRESSURE.md) assumed a zero-cycle decision. Charging a clock **after** reset raised the fastest table's missed deadlines from 224 to 449. Most of the address is available much earlier. This experiment moves a one-clock table read ahead of reset and separately asks how well a post-reset lookup could perform if the wait were free to change.

## What the controller knows

The [synthetic workload](../examples/blind.txt) runs on a 2 × 2 signed array with one shared byte port. The first result remains visible during an update. Reset cancels the update one edge after its fifth accepted output byte. A third job then starts cold. All three ready masks continue advancing during idle clocks.

| Clock | Information available | Controller action |
| --- | --- | --- |
| 0–2 | First three accepted-read indicators | Shift into the first word |
| 6–8 | Second sample of the same period | Shift into the second word |
| 9 | Both words complete | OR them to obtain history h and read rows 2h and 2h+1 together |
| 10 | Both candidates captured | Hold both through the remaining work |
| Reset R | Current clock parity | Select the even or odd candidate and cancel pending output |
| R+1+w | Selected wait w has elapsed | Begin retry for the unchanged layout |

The model uses actual **accepted** inputs. No future ready mask, fault position or completion time feeds the controller. In general the first ready clock is the sampling offset plus the word length plus one. Reset on that clock is legal. One clock earlier is rejected. The [boundary test](../tests/test_lookup.py) uses a short job to force both cases. The selected layout, wait and caps come from captured copies. The checker independently reconstructs both rows, including the unused one.

For this fixed layout, each row needs one wait bit and five two-bit limits. A straightforward implementation uses an 8 × 22-bit table and **22 temporary data bits** for the pair, plus validity and control logic. That is twice the width of a single 11-bit word at the same 176-bit table capacity. The 187 B payload reservation is unchanged. The model assumes a full pair can be read in one clock and parity selection fits the reset cycle. These are design assumptions. There is no synthesized area, clock frequency, power estimate or board measurement.

## Fitted workload

The deadline is 479 elapsed clocks. All schedules pass all 60 clean starts. The earlier and retry losses together cover 3,190 single denials. Each column of changes is relative to the original repeated-window controller without caps.

| Schedule | Total retry idle clocks | Earlier late / 2,170 | Retry late / 1,020 | Total late | Saved | Newly late |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Original | w | 167 | 205 | 372 | 0 | 0 |
| Serial | 1 + w | 166 | 283 | 449 | 133 | 210 |
| Shared | 1 | 111 | 208 | 319 | 133 | 80 |
| Pair | w | 111 | 113 | 224 | 153 | 5 |
| Protected | w | 123 | 144 | 267 | 105 | 0 |

Serial, shared and pair use the **same** prefetch limits. Serial and shared model the lookup as an idle clock. Sharing the lookup clock with the requested wait saves 130 cases. Preparing the pair recovers a further 95 with no newly late cases relative to shared. Relative to the original controller, five earlier passes still fail with the pair. The protected variant changes the limits to avoid these five regressions at the cost of more misses overall.

**Trace to inspect.** Start at (0, 0, 0) and deny the first retry byte of tile 0, panel A. Rows 2 and 3 are ready at 10. Reset at 276 selects row 2 with w = 1. Serial loses the read at 279 and takes 480 clocks. Shared and pair lose it at 278 and take 475. Always match the same logical transfer in each clean schedule before denying it. The absolute clock may differ.

## Is one idle clock optimal?

The [joint search](../examples/joint.py) varies total idle time and all 432 useful cap vectors separately at each observed address. It requires every clean start to pass. The read, write and commit periods are 6, 2 and 5. Their least common multiple is 30. Adding 30 idle clocks preserves all suffix handshakes with a 30-clock shift, including the same denied read ordinal. Cache and staging begin cold. The shift cannot improve any deadline and worsens total elapsed time. A minimum delay of d therefore requires only d through d+29.

The address and reset do not depend on the retry choice. The primary and secondary objectives sum over disjoint addresses, so each row can be optimized separately. The search minimizes misses and then newly late cases or reverses the two objectives for protection. It breaks ties by total clocks, delay and cap vector. Twelve addresses are reached. The other four retain the original full caps and zero requested wait for pair mode.

- With a mandatory post-reset lookup, both objectives select one clock total at every reached address. Even minimizing new misses first leaves 80 newly late cases.
- With the precomputed pair, the optimization independently recovers the two previous tables at the reached addresses.
- The audit reconstructs the fault groups from accepted beats and actual reset times. It computes suffix durations from a separate Python service calendar for 432 vectors × 60 rotations × 18 outcomes, including clean execution. All **466,560** durations agree with the fast model. Rescoring with those durations reproduces every winning row. Only the selected schedules receive full C++ replay.

These bounds apply to this address function, mesh, fixed split and workload. They do not rule out other arbitration or caching strategies.

## Equal bandwidth, different outcomes

Freeze all tables. Rotate the read pattern over six starts, the alternating write pattern over two and the commit pattern over five. Each read mask offers three slots per six clocks. Compare only the 17 logical retry reads at each start, since earlier traffic can change. The viewer covers exactly this subset. The second and third patterns were withheld from fitting.

| Read pattern | Original | Serial | Shared | Pair | Protected | Clean late, original → pair |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 001101 | 205 | 283 | 208 | 113 | 144 | 0 → 0 |
| 000111 | 680 | 764 | 675 | 677 | 677 | 32 → 32 |
| 001011 | 490 | 540 | 510 | 425 | 477 | 19 → 16 |

Each count in the five policy columns is out of 1,020. Clean counts are out of 60. The burst pattern reaches rows 0, 1, 14 and 15 that never occurred during fitting. A three-clock service gap can also change the reset time. Many starts already miss without injection, so the table counts late completions and cannot attribute every miss to a lost read. The pair recovers only three cases on the burst pattern. At (0, 1, 2), denying tile 0's first A byte finishes at 478 with serial and 488 with pair. Earlier launch can miss a useful service window.

## Reproduce

From the project root, run the following commands. The full replay is optional and may take several minutes.

```sh
make all
python3 -B -m unittest discover -s tests -p test_lookup.py -v
python3 -B examples/joint.py --audit
python3 -B examples/lookup.py
python3 -B examples/lookup_view.py
node tests/lookup.cjs
make check
```

The replay writes raw matched records under the build directory. On the fitted mask, original counts come from the checked [pinned reference](../examples/disturbance.js) validated in the [previous experiment](PRESSURE.md). It runs the four alternatives and all held-out schedules in C++ with independent clock, payload and publication checks. The [exporter](../examples/lookup_view.py) compares the regenerated viewer data byte for byte. Use its explicitly requested `--write` option only to replace the fixture. The standard suite tests the stored viewer data and the fast search. Replaying all five schedules and the full calendar audit are separate commands.

For a direct CLI check, use the [483 and 478 clock example](PRESSURE.md#reproduce-a-saved-deadline) and add `--prepare-pair 1` before the input redirect. The two times must stay the same. Inspect the JSON field `prepared` for the base address, ready clock and both stored rows.
