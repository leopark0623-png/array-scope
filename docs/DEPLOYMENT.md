# Screening a controller before deployment

Should the [five-clock issue policy](ISSUE_WINDOW.md) be enabled on every family where it helped in training? This experiment freezes a configuration table before evaluating longer stalls. Open [Deployment test](../deployment.html) locally and try **Smallest +5 case**. Then toggle each change individually.

## Result

| Policy | Total cycles | Faster | Tied | Slower | Worst extra cycles | More than two extra |
|---|---:|---:|---:|---:|---:|---:|
| Immediate | 56,241 | 0 | 1,920 | 0 | 0 | 0 |
| Raw training choice | 56,238 | 86 | 1,752 | 82 | 9 | 35 |
| Gated | 56,198 | 36 | 1,871 | 13 | 5 | 4 |
| Load only, same gate | 56,202 | 35 | 1,872 | 13 | 5 | 4 |

Every comparison uses immediate issue on the same input. The gate bypasses 114 of 120 families (95%). It discards several wins along with many losses. Even the best total saves only 43 cycles, about 0.08%. The initial pause accounts for 39 of those 43. Only two inputs in family 42 gain from the actual decision bits. The extra logic has little support here if total cycles are the only objective.

All 13 gated losses occur in the final scenario. Across its 480 jobs, immediate takes 14,611 cycles and gated takes 14,638. The two-cycle screening limit fails on four inputs. It is an empirical deployment rule, with no worst-case guarantee on unseen traffic.

## Protocol and separation

1. **Train** one candidate on four jobs per family with the earlier cold-read search. The family is supplied externally. Of 120 families, 101 already choose bypass. A zero word still consumes the initial read if enabled.
2. **Develop** on the previously published rotations plus single changes. Increase one flight by one clock at offsets 0 through 5, or suppress one high READY bit at offsets 1 through 6. All offsets are relative to the first issue decision after the last reset.
3. **Validate** on the cross product of one flight change and one READY change. Deduplicate per family and exclude training and development inputs. For each panel require strictly lower total cycles and no more than two extra cycles on any individual job. Any failure disables the family. The [selection log](../examples/deployment.csv) records the first failed panel. Both panels are scored for every candidate. There are 5,584 development and 13,920 validation cases including bypass families. All 13 rejections occur in development. Validation removes no further families.
4. **Freeze** the [table](../examples/deployment.hex) before generating test results. Enable families 42 through 47. Family 42 uses word 0x00020400. The other five use enabled zero words. No choice depends on the scenario or input index at test time.
5. **Test** the same words on four scenarios per training input. The first two preserve the base flight phase. The others rotate the repeating pattern forward by one sample before adding both delays. Each burst starts at the first high READY at or after its listed offset.

| Scenario | Rotate | Flight offsets and extra cycles | Earliest burst | Length |
|---|---|---|---:|---:|
| early | No | +2 at 0, +1 at 2 | 1 | 2 |
| late | No | +1 at 1, +3 at 4 | 4 | 3 |
| rotate | Yes | +1 at 0, +2 at 3 | 2 | 3 |
| tail | Yes | +2 at 2, +3 at 5 | 5 | 4 |

The [test rows](../examples/deployment_test.csv) include the realized burst offset. The 1,920 family/input combinations contain **1,280 distinct jobs**. All are disjoint from the union of earlier inputs. Some families share a job because they share one flight pattern or READY mask. Training and screening are separate within each family. Earlier panels can share inputs across families.

## Sensitivity to repeated jobs

The [balanced audit](../examples/deployment_balanced.csv) groups identical jobs by their full Python job value, including timing tables, reset history and controller configuration of the stream. It averages across family choices within each group, then sums those averages. This gives equal weight to each distinct job. The immediate total is 38,753. Raw costs 38,778, gated 38,727.6 and load only 38,730. The fraction comes from averaging integer simulations. The raw result switches from a three-cycle saving to a 25-cycle loss under this weighting.

Numerator and denominator store that weighted sum exactly. The varying-cost column counts groups in which family selection changes completion time. The last column counts groups with at least one loss. Repeated jobs are correlated, so the counts do not estimate a real device's failure probability.

## Isolating the five-cycle loss

Family 44, input 3 uses a four-term job after reset. Immediate issue completes in 26 cycles, gated in 31. The enabled zero word postpones the first grant from clock 7 to 8. With rotation, the first reply is then due at 12. READY is already low at 11–12 and 16–17. Suppressing clocks 13–16 closes the gap. Transfer occurs at 18. Both slots are occupied before the first transfer. The four-clock reuse guard then delays request 3 until 22. The final collection moves from 23 to 28.

After freezing and evaluating the policy, the demo replays all 16 subsets of the four changes against a matched immediate run. Bits 0 through 3 respectively select rotation, flight additions at clocks 9 and 12, and the READY burst. The original difference is −4. Rotation alone gives +1 and the burst alone gives −1. Together they give +5 even with both flight additions removed. This is the smallest subset preserving the full loss among these four factors. The diagnostic replays add no samples to the test totals.

## Reproduce

Use C++17, Python 3.10+ and Node.js 18+ from the project root.

```sh
make -j4 all build/preview
python3 -B -m unittest discover -s tests -p test_deployment.py
python3 -B examples/deploy_study.py --audit
python3 -B examples/deploy_study.py --check
node tests/deployment.cjs
python3 -B examples/deploy_study.py --fixture 44 tail 3 > build/tail.in
build/preview --deploy < build/tail.in > build/tail.json
```

The last command should report 31 cycles and signed result −31,826. The [driver](../tests/preview.cpp) accepts a zero-lookahead window fixture with the whole table in hex followed by a zero-based family index before READY. The [decoder](../src/deployment.hpp) accepts two ASCII bytes IW, version 1, one unsigned count byte and that many big-endian 32-bit entries. Zero disables. Bit 31 enables the low 30 bits and bit 30 must be clear. The decoder rejects a malformed unselected entry as well. The caller supplies the correct family. A valid but incorrect family index cannot be detected from this header.

The [experiment](../examples/deploy_study.py) audits all 3,118 panel inputs with active training candidates against C++ and explicit deferral replay. Disabled candidates match immediate by construction. The test runs the decoded C++ table on every input, comparing the live log with Python queue predictions and the complete stream with manual replay. The replay shares the C++ datapath. The 484-byte table includes its header. Lookup and configuration happen before the job. The enabled word read consumes one simulated clock. These are synthetic software results. No hardware timing, area or power is inferred.
