# Learning from stalled reads

Can a controller decide when to delay the first request without reading a future latency table? In this experiment it watches a previous job on the same memory schedule. A completed transfer is ambiguous when the receiver is stalled. The **VALID** pin still reveals an offered reply.

Open [History](../history.html) locally. Start with **Hidden reply**. At clock 10 the receiver cannot accept a reply. Change the prior phase from 412 to 441. Both jobs show zero transfers, yet 441 has a reply waiting. Switch back to 412 and toggle READY at 10 to see which controller changes its mind. **Stale history** and **Invalidate** replay the same phase change with and without reusing the old decision.

## What the controller knows

Each trial runs two separate four-term INT8 dot products using the [startup fixture](PAUSE.md). Each has resets at 0 and 4, a stale transfer at 5, two credits and a four-clock reuse guard. Flight times repeat from clock 7. In phase 412, for example, requests issued at clocks 7, 8 and 9 take 4, 1 and 2 clocks respectively. Only the test bench receives that label.

The [C++ gate](../src/history_gate.hpp) attaches to the existing zero-lookahead issue port. The first job issues immediately. On that job the gate samples clocks 8–10, after the first grant. It stores the decision across jobs. The next job can wait once at clock 7 and then issues greedily. The controller never delays a return. A paused job changes its own evidence, so its samples cannot overwrite the previous decision. An invalidation forces immediate issue and starts learning again.

**Contract.** Leave `begin()` at its default unless the caller guarantees the same phase relative to clock 7, one of the six supported schedules, the same reset and issue configuration, and a completed prior job. The caller supplies one trust bit. READY can change independently. An ordinary reset does not guarantee phase continuity. The gate cannot detect a false guarantee before its first decision. No deployment settings change automatically.

## Find the smallest observation

For each of six phases and eight possible three-bit READY histories, the [Python verifier](../verify/history.py) projects the trace onto every subset of the permitted samples. For each projection it groups indistinguishable histories. A group can enable the pause only when every compatible phase has a nonpositive worst delay in the [24-bit paired search](../verify/pause.py). This test is sufficient because future READY words are independent of prior READY. Phases 412 and 414 pass, giving 16 eligible histories.

| Available observations at clocks 8–10 | Smallest useful selection | Histories enabled out of 48 |
|---|---|---:|
| Transfer alone | None | 0 |
| Transfer and READY | Transfer at 8, 9 and 10 plus READY at 10 | 8 |
| VALID | VALID at 8 and 10 | 16 |

The transfer rule needs no transfers and READY high at 10. The VALID rule needs two low samples. The first immediate requests issue at 7 and 9. Phases 124 and 144 offer the first reply at 8. Phase 241 offers at 9 and still has a reply at 10, whether the first was accepted or held. Phase 441 offers the second reply at 10. Neither 412 nor 414 can offer by 10. This explains why sampling VALID at 9 adds nothing in this set.

These minima count binary samples in fixed subsets of the specified pins. They do not estimate gates, register count, power or maximum clock frequency. The [subset results](../examples/history_taps.csv) show one best choice per budget. The [pin table](../examples/history_pins.csv) stores samples as three-bit integers with clock 8 in the high bit.

## Matched trials

The [driver](../tests/history.cpp) checks both jobs against fresh immediate streams and the signed result −31,826. The [study](../examples/history_study.py) compares the pause decisions, READY, transfer and VALID vectors, and both runtimes to the Python queue model. Each prior job varies READY at 8–10 and each second job at 8–15. READY is high elsewhere. Only the second job contributes to the reported difference. A dedicated calibration run would cost time. This study assumes an existing prior job is available.

| Rule and condition | Pairs | Faster | Slower | Net cycles vs immediate |
|---|---:|---:|---:|---:|
| Transfers + READY, stable | 12,288 | 1,184 | 0 | −2,720 |
| VALID, stable | 12,288 | 2,368 | 0 | −5,440 |
| Transfers + READY, change hidden | 61,440 | 1,184 | 2,912 | +2,984 |
| VALID, change hidden | 61,440 | 2,368 | 5,824 | +5,968 |
| Transfers + READY, invalidated | 61,440 | 0 | 0 | 0 |
| VALID, invalidated | 61,440 | 0 | 0 | 0 |

The [six rows](../examples/history.csv) count policy trials. The same job pairs run under different policies. Within the eight-clock sweep the worst loss is seven cycles. Separately, training on 412 and silently switching to 241 with a longer receiver stall produces a 19-to-36-cycle regression. Invalidation restores 19 cycles.

## A counterexample even without a phase change

Expand the set to all 27 three-digit schedules over 1, 2 and 4. No group in any of the three observation families can now justify a pause under the no-loss rule. For example, 444 looks quiet just like 414. A stable 444 job can take **35 cycles instead of 24**. With 242, an accepted reply at 9 evades both VALID samples and a pause can cost 16 cycles. This is why the six-phase restriction matters.

The [additional 21 phases](../examples/history_aliases.csv) include the number of matching histories for each rule, the Python worst-case word, and immediate and unconditional pause times. The C++ study replays that word for every prior three-bit history with trust asserted and withdrawn. It checks the selected action, which can bypass even when the unconditional pause is harmful. The longer search is exhaustive in Python. This experiment directly enumerates the shorter paired panel in C++ and uses selected C++ witnesses for the longer horizon.

## Reproduce

Use Make, C++17, Python 3.10+ and Node.js from the extracted project root.

```sh
make build/history
python3 -B -m unittest discover -s tests -p test_history.py
python3 -B examples/history_study.py --check
node tests/history.cjs
printf 'V 0412111 1241110100011100000000000000\nV 0412111 0241110100011100000000000000\n' | build/history
```

Each line starts a cold gate in V or R mode. Each following token contains the trust bit, three phase digits and 3–24 READY bits. Each job prints six numbers in order — pause flag, READY, transfers, VALID, immediate cycles and controlled cycles. The last two numbers of each line should be 19 and 36, then 19 and 19. All results are synthetic software simulations. Hardware equivalence and timing remain open.
