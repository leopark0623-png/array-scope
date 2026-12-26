# Does saving a read ID speed up recovery?

The trace reader can launch a new request while a cancelled one drains. An early launch is useful if it overlaps memory latency, but a second reset may cancel it too. Should the reader deliberately leave an ID available for that possibility?

[Open the offline replay](../trace-reader.html#recovery) after extracting the project. Pick a case and follow one record. The final issue supplies the delivered word. The earlier attempts show exactly which reads did no useful work.

![Record one issues at 95, 190 or 173 depending on the recovery rule](../examples/retry_guard.svg)

## Keep storage and bandwidth fixed

Every comparison uses the [same four jobs](TRACE_BUDGET.md#separate-cancelled-reads-from-live-credits), two readable ring words and two live response credits. A cancelled request still owns its physical ID through its return edge. With two, three or four IDs, the [C++ reader](../src/trace_port.hpp) has three issue policies.

- **Eager** uses the first available ID whenever a response credit and a record are available. This remains the default.
- **Head** permits only the first undelivered record while cancelled requests remain.
- **Spare** permits a later record during that interval only if two or more IDs were free at the start of the edge.

The scheduling decision follows delivery and reply processing. The last stale reply releases the restriction on that edge. Only IDs free before the edge can be assigned. A reset suppresses issue. Neither restriction delays an eligible head. Both apply to new reads as well as retries. Head needs a test for outstanding cancellations and an unserved predecessor. Spare also needs a test for two free IDs.

A **gate wait** is an otherwise legal issue opportunity suppressed by the rule. A **discarded read** is an attempt other than the final issue of its record. This includes completed reads invalidated before delivery. A **stale return** arrives after cancellation, including on the reset edge. **Joint completion** waits for matrix publication, trace delivery and all physical replies. All times below are simulated clocks.

## Matched results

The [sweep](../examples/retry_guard.py) replays 192 earlier reader reset schedules and 128 additional synthetic inputs with seed 148. The latter vary first latency over 13, 31, 52 and 79 clocks and retry latency over 5, 33, 77 and 111. They include four periodic ready masks and adjacent resets. Each row compares against Eager at the same ID count. Negative changes in discarded reads mean fewer attempts. Positive clock changes mean more time in aggregate.

| Inputs | IDs | Rule | Earlier / tied / later | Discarded read change | Joint clock change |
| --- | ---: | --- | ---: | ---: | ---: |
| Original | 2 | Head or Spare | 0 / 192 / 0 | 0 | 0 |
| Original | 3 | Head or Spare | 58 / 74 / 60 | −59 | +509 |
| Original | 4 | Head | 0 / 77 / 115 | −98 | +1,815 |
| Original | 4 | Spare | 5 / 129 / 58 | −39 | +945 |
| Additional | 2 | Head or Spare | 0 / 122 / 6 | 0 | +16 |
| Additional | 3 | Head | 20 / 52 / 56 | −36 | +858 |
| Additional | 3 | Spare | 20 / 52 / 56 | −36 | +856 |
| Additional | 4 | Head | 9 / 52 / 67 | −64 | +1,518 |
| Additional | 4 | Spare | 9 / 80 / 39 | −15 | +507 |

All three rules deliver the same signed result and record sequence. No restriction reduced total joint clocks in any row. The distribution of reset times matters, and the selected cases do not estimate how often real hardware would reset.

## Replay a gain and a loss

**Consecutive resets.** Use four IDs, first latency 31, retry latency 111, ready mask `10111` and reader resets at 30, 31, 40, 41, 59 and 86. Head suppresses 65 opportunities and cuts discarded reads from six to four. Record zero makes its successful attempt at 87 instead of 144. Joint completion moves from 328 to 270. Spare finishes at 313.

**Late second read.** Use four IDs, latencies 48 and 128, an always-ready sink and resets at 43, 61 and 63. All policies discard four reads. Eager reissues record one at 95. Head waits for the last cancelled return at 190, then issues on another free ID. Delivery moves from 224 to 319, delaying the final installation by the same 95 clocks. Joint completion rises from 274 to 369. Spare issues at 173 and finishes at 352.

**Slow sink.** With four IDs, latencies 31 and 111, mask `0000001` and resets at 83 and 86, all three matrices publish in 248 clocks. Joint completion takes 248, 315 and 322 clocks respectively. The delay is entirely in the trace tail.

## Progress and verification

The [Python ledger](../verify/trace_reader.py) derives live and cancelled ownership from issue epochs, independently reconstructs the first permitted launch and checks every edge. The [coupled verifier](../verify/coupled.py) also checks the reported gate waits. The [tests](../tests/test_retry_guard.py) reject the wrong policy, same-edge ID reuse, altered counters and a stalled head. They exercise latency extremes and a sink ready once per 32 clocks.

For a resident head after the last reset, let L be the larger read latency, T the ID count and P the ready period. A conservative watchdog allows 2(L + T) + P + 1 clocks. If all IDs are busy, outstanding reads have bounded latency and at most T returns can compete for the single reply port before a free ID appears. No follower can jump ahead of an unissued head. Once issued, at most T−1 older or tied requests can precede its reply. A registered offer then waits at most one ready period. The check starts after the last reset, append and any preceding delivery. It assumes finite resets and a periodic sink that accepts at least once per period. It does not bound the time until the producer offers a new record.

## Run locally

Use Make, a C++17 compiler, Python 3.10+ and Node.js from the project directory.

```sh
make retry-guard-check
python3 -B - <<'PY'
from examples.retry_guard import POLICIES, replay
for case in [(48,128,'1',(43,61,63)), (31,111,'10111',(30,31,40,41,59,86))]:
    for policy,job in zip(POLICIES,replay(case,4)):
        print(policy,job['joint'],job['wasted'],job['useful'])
PY
```

For `build/coupled`, place `--recovery head` or `--recovery spare` after any `--reader-tags` setting and before `--observe-data`. The optional policies add `recovery_waits` to the output. The check regenerates 2,880 model runs and compares the bundled data. The [viewer test](../tests/retry_guard.cjs) exercises six cases and four records with a DOM stub. No RTL, hardware timing, energy or silicon area results are implied.
