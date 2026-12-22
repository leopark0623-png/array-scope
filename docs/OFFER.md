# What can a memory receiver learn from a stalled reply?

[Interactive experiment](../offer.html) · [128 timing trials](../examples/offer_trials.csv) · [792 scheduling comparisons](../examples/offer.csv)

A read can finish inside the memory before the receiver ever sees it. This matters when a controller uses past response times to decide whether to issue now or wait one clock. The experiment asks two separate questions. Can a receiver recover the time spent in flight? Does learning from cleaner samples make a dot product finish earlier?

## Change one launch to expose a hidden delay

Open `offer.html` from the extracted project. Switch between issuing at clock 5 and waiting one clock. The experiment uses an eight-term signed dot product, two slots, fixed allocation priority, guard 7, zero sequence bits and a repeating ready mask of `1100`. The 64-entry flight table contains ones except at index 6, where the delay varies from 1 to 64. Each row in the [trial table](../examples/offer_trials.csv) gives the smallest delay producing the same complete wire event list under that launch schedule in `wire_class`.

| Flight of the read issued at 6 | Due | First visible with issue at 5 | First visible if 5 is skipped | Transfer if 5 is skipped |
|---:|---:|---:|---:|---:|
| 1 | 7 | 9 | 7 | 8 |
| 2 | 8 | 9 | 8 | 8 |
| 3 | 9 | 9 | 9 | 9 |

The first read normally occupies the port at 6 and 7, then transfers at 8. For the next read, three different service times produce the same observations, even with the entire wire history available. There are **62 distinct histories for 64 delays**.

Defer only clock 5. The read at 6 now owns slot zero. Memory returns the earliest due reply, breaking ties by earlier issue. The read at 6 wins a tie with the younger read, and the receiver is ready when the younger read could first appear at 8. For this stimulus the first hold or take on slot zero minus 6 recovers **all 64 delays**. Looking only at transfer time would still conflate delays 1 and 2. This is a controlled identification experiment. A different launch changes which operand sees the delay. The result depends on the mask, arbitration and phase-indexed service model.

## Three sampling rules

For a live read the observable timestamps are issue, first offer, acceptance and ordered collection. The simulator also knows when service was due. Only the offline analysis uses that extra timestamp to score samples.

- **Accept** learns elapsed time through acceptance. That includes hidden queueing and visible holds.
- **Offer** saves the age on first presentation. It removes visible holds but can include queueing.
- **Clear** uses the first age only if it equals one or the previous clock had no transfer. A transfer includes a discarded stale response. Otherwise keep the previous estimate.

All three update the [same parity predictor](PREDICT.md) at acceptance, saturate at seven and start cold after reset. No periodic probes are enabled in the comparison. An interrupted hold cannot train its replacement.

Why can Clear trust the samples it keeps? Flight takes at least one clock. If a reply was already due on the preceding edge, the work-conserving single port had something to present. A held reply would still own the port now. For a different reply to appear for the first time now, the preceding edge must therefore have completed a transfer. This implication works in one direction. The previous transfer can finish one clock before the new reply actually becomes due. The argument assumes locked offers and a live reservation across the interval.

With existing issue timestamps, Offer needs three extra bits per credit for unseen or an age from one to seven. Clear also encodes a rejected observation, so it needs four bits per credit and one global bit for the previous transfer. With two credits this adds **6 or 9 logical bits** to the seven-bit controller. These are encoding estimates. The C++ model uses integers and logs events for replay. No RTL area or timing measurement is implied.

## Scheduling results

The [original grid](PREDICT.md) has 432 eight-term and 72 thirty-two-term jobs. A [separate grid](../examples/offer_cases.py) fixed before implementation crosses six service patterns, four ready masks, three reset settings, two guard and sequence-width configurations and two slot policies. All 288 additional jobs have eight terms. Each job uses one output, one tag and two read credits. The [offline search](LAUNCH.md) knows future service and readiness and preserves the slot rule and restart history.

| Grid | Rule | Total clocks | Faster / equal / slower than immediate | Retained samples with wrong age | Skipped |
|---|---|---:|---:|---:|---:|
| Original 504 | Immediate | 23,779 | — | — | — |
| | Accept | 22,669 | 240 / 204 / 60 | 2,260 | 0 |
| | Offer | 22,766 | 238 / 199 / 67 | 468 | 0 |
| | Clear | 22,839 | 204 / 240 / 60 | 0 | 794 |
| | Offline | 20,637 | — | — | — |
| Additional 288 | Immediate | 11,971 | — | — | — |
| | Accept | 11,792 | 86 / 136 / 66 | 1,530 | 0 |
| | Offer | 11,802 | 85 / 137 / 66 | 496 | 0 |
| | Clear | 11,754 | 88 / 164 / 36 | 0 | 831 |
| | Offline | 11,290 | — | — | — |

In the CSV, `queued` sums clocks from due to first offer, `held` from first offer to acceptance and `waits` counts voluntary issue deferrals. Each rule produces its own schedule. The `wrong` count compares retained ages with the synthetic flight clipped to seven, before any prediction of a future read. Clear retained 6,439 of 8,064 samples. All matched, yet it took **170 extra clocks** across the original grid compared with Accept. Totals weight longer jobs more heavily. These deterministic grids give no workload frequency estimate.

- **404** has constant flight. The read at 6 first appears at 9. Both Accept and Offer learn three and take 39 clocks. Clear skips it and finishes in 36. Across 108 original constant-flight jobs, the six Accept regressions fall to zero with Clear.
- **444** has no hidden queueing. All 16 odd-phase reads look ambiguous. The odd entry stays cold, so Clear takes 116 clocks while Offer and Accept take 87. The offline minimum is 85. There is still some information in a rejected sample. The read at 18 appears at 19 ahead of the read at 17. Since ties favor older issues, the older read must be due after 19. Its first offer at 21 bounds its flight to three or four clocks.
- **465** reverses phase at 52. Immediate takes 107 clocks, Accept 115, Offer 99, Clear 96 and offline 88. Across all 66 phase reversals, Clear halves the number of regressions from eight to four while total clocks rise from 6,722 to 6,734.

## Reproduce and audit

Use C++17, Make, Python 3 and Node.js from the project root. The viewer runs locally without a server.

```sh
make all
python3 -B examples/offer_study.py --capture 404 clear > clear.json
python3 -B examples/offer_study.py --capture 444 offer > offer.json
python3 -B examples/offer_study.py --check
python3 -B -m unittest discover -s tests -p test_offer.py -v
node tests/offer.cjs
```

[The study](../examples/offer_study.py) checks signed results, replays each learned schedule as explicit waits and compares its trace with that replay. [The checker](../verify/prediction.py) reconstructs first presentations from wire events. [Tests](../tests/test_offer.py) decode each controlled delay, perturb future inputs, interrupt a hold with reset and reject altered training logs. The experiment covers synthetic software traces. Device latency, RTL equivalence and implementation cost remain open.
