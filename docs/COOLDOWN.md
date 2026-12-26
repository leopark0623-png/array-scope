# How long should a reader keep an ID free?

A reset cancels the reader's work, but each outstanding request keeps its physical ID until its reply arrives. Issuing a younger request immediately can leave no ID for the next restart. Waiting for every stale reply can delay a useful read for hundreds of clocks. This experiment tests a short reservation window on the same signed matrix workload.

[Open the offline inspector](../trace-reader.html#cooldown) · [Review the four-job workload](../examples/trace_budget.py) · [Earlier recovery policies](RETRY_GUARD.md)

![Maximum gap in clocks for the four policies on 432 matched inputs with three IDs](../examples/cooldown.svg)

## Decision at the clock edge

All four policies share a two-word ring, two live response credits, one reply lane and the same physical ID budget. Eager issues whenever eligible. While cancelled reads remain outstanding, Head allows only the oldest undelivered record and Spare protects the last free ID against younger reads.

Cooldown limits that protection to ages 1 through 7 after each request's first cancellation. At reset edge t the [C++ model](../src/trace_port.hpp) loads 7 for each newly cancelled request. Later resets consume time without refreshing the old timers. At t+8 an old request still owns its ID but no longer protects another one. A stale reply retiring now stops exerting pressure immediately. Its own ID becomes available next clock. The oldest record always bypasses the guard and still needs an available ID and credit.

Seven fits a three-bit countdown. This costs 6, 9 or 12 logical state bits for two, three or four IDs, plus update and decision logic. This accounting excludes existing request state. No extra response slots or ports are assumed. Seven is a design choice. The study does not establish an optimal window.

## Reproduce

From the project directory, with the C++17, Python 3.10+ and Node.js tools used by the project, run

```sh
make cooldown-check
python3 -B examples/reset_subset.py reduce --path cooldown 3 37 42 10010 53 99 > build/loss.json
python3 -B examples/reset_subset.py check build/loss.json
```

The [generator](../examples/cooldown.py) compares a fresh sweep with the checked-in data. The [Python reader](../verify/trace_reader.py) reconstructs age from cancellation dates independently of the C++ countdown. The checks cover the matrix result, transaction history, ordered delivery and head progress after the last reset. The [boundary tests](../tests/test_cooldown.py) include repeated reset, retirement at expiry, changed future readiness and an incorrect-policy control. The inspector reads precomputed results and needs no server.

- **Matched schedules.** Seed 151 pairs first-read latencies 19, 37, 57 and 83 with retry latencies 14, 42, 71, 97, 139 and 179 and six repeating ready masks (`1`, `10010`, `00101`, `00001`, `00000001`, `1101101`). Each of 144 families shares an initial reset at edge 47–65. The three continuations have no second reset, a gap of 3–8 clocks or a gap of 9–63. This deliberately overrepresents short gaps near the window. For each policy and budget, both two-reset traces must match the single-reset trace up to the edge before the second reset. That gives 3,456 prefix comparisons.
- **Stress schedules.** After the matched study, the same rule was tested on 256 other inputs with seed 15101. First and retry latencies range from 1–128 and 1–256 respectively. One ready edge occurs per period of 1–16 clocks at a random phase. Each input has 2–7 distinct reset edges sampled from 12–180. The two sets are disjoint from each other and the earlier 320 inputs.

## Results in simulated clocks

Joint time ends when both the matrix and trace are complete. For each input and ID budget, subtract the smallest joint time among the four policies from each policy's time. The maximum of those differences is the **worst gap**. This retrospective baseline can choose a different policy on every input. Peak is the largest raw joint time.

| Set | IDs | Mean Eager → Cooldown | Worst gap | Peak | Faster / tied / slower vs Eager |
| --- | ---: | ---: | ---: | ---: | ---: |
| Matched | 2 | 262.60 → 262.60 | 0 → 0 | 545 → 545 | 0 / 432 / 0 |
| Matched | 3 | 248.86 → 246.78 | 131 → 21 | 504 → 504 | 33 / 397 / 2 |
| Matched | 4 | 240.16 → 236.54 | 40 → 21 | 400 → 400 | 72 / 359 / 1 |
| Stress | 2 | 402.98 → 402.98 | 30 → 30 | 726 → 726 | 0 / 256 / 0 |
| Stress | 3 | 390.06 → 387.99 | 173 → 173 | 770 → 738 | 6 / 246 / 4 |
| Stress | 4 | 376.79 → 376.01 | 126 → 126 | 717 → 717 | 9 / 245 / 2 |

With three IDs the single-reset group ties Eager throughout. Short gaps save 906 clocks in total. Long gaps cost eight, leaving a net saving of 898 across 432 inputs. With two IDs, one cancelled request and one live head already exhaust the pool, so the extra gate has little room to act.

## Three cases to inspect with three IDs

1. **Useful wait.** First 19, retry 179, mask `00000001`, resets 62 and 70. Eager retries record 2 at edge 66 and loses it to the next reset. The useful attempt starts at 243. Head and Spare wait until 242. Cooldown issues the useful attempt at 81. The last delivery is at 279 and matrix publication takes 301 clocks. Joint time falls from 432 to 301.
2. **Unnecessary wait.** First 37, retry 42, mask `10010`, resets 53 and 99. Record 3 moves from issue edge 101 to 107 and delivery edge 145 to 150. Matrix publication stays at 144 clocks. Joint time rises from 146 to 151. The reduction command above preserves the timing effect with reset 99 alone.
3. **Window too short.** Select the stress set and largest Cooldown gap. First 111, retry 250, mask `1`, resets 32, 66 and 175. Eager and Cooldown take 738 clocks. Head and Spare take 565. A short countdown cannot protect the reader across every long retry.

Keep Eager as the default. These 8,256 C++ runs vary timing and ID count on one synthetic matrix chain. They estimate neither reset frequencies in service nor device speed, area or energy. The new rule has no RTL timing or synthesis result.
