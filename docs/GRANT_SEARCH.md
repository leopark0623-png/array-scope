# How many bursts reproduce the bus?

[Open the lab offline](../grant-lab.html) · [All solutions and witnesses](../examples/grant_search.json) · [Original ID conflict](BURSTS.md)

A return credit frees room for another memory request. The reference can return two credits on any enabled clock. Can a narrower channel reproduce the same read issues and incoming data by occasionally returning two?

**Four permissions suffice, and three always fail for these two traces.** Restricting the search to the 12 double transfers in the reference found one minimum schedule per trace. Allowing every enabled clock gives **54** per trace. A controller can move a return within a window and still present the same bus signals.

## Try a near miss

Extract the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip) and open `grant-lab.html` with its adjacent `examples` folder intact. The page uses a local decision tree. No server or compiler is needed.

1. Start with **176 clocks**. At clock 132 the replies agree, but only the reference issues read ID 0/0/2. Add clock **130** to the three selected clocks to recover that issue.
2. Click **Clear** and select **85** and **128**. At clock 69 both receivers have READY low. Only the reference asserts VALID. Counting successful transfers would miss this difference.
3. Try **65, 88, 113, 130**. Expand **Replay this selection in C++** for commands to run the full reference and this alternative. The timeline shows enabled clocks, your selections and the first mismatch. The [paired viewer](../credit-sink.html#bursts) shows internal counters for fixed examples.

## What counts as a match?

The synthetic 3 × 9 by 9 × 3 signed product uses resets at 0 and 1, a fixed delay on logical read 0 and a registered two-credit sink. The grant mask repeats `10010` from clock zero. A selection permits a second return only if two credits are already pending. A selection during reset or with insufficient debt still consumes one permission. The search includes every enabled clock before the reference becomes idle.

Match all 55 read issues by clock, tag, slot and sequence, plus every receiver sample including reset, VALID, READY, ID, lane mask and signed bytes. Also match output values, publication time and drain time. Internal balances can differ. The [earlier comparison](BURSTS.md) explains why fixing the slow read matters.

| Delay | Clocks | Enabled | Schedules with 0–4 permissions | Matches | Representative runs | Representative clocks |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 21 | 176 | 71 | 1,031,347 | 54 | 679 | 119,504 |
| 42 | 196 | 79 | 1,584,741 | 54 | 679 | 133,084 |

Choose one clock from each column. The search checks the entire Cartesian product against the exact set of winners.

| Delay | First | Second | Third | Fourth |
| ---: | --- | --- | --- | --- |
| 21 | 63, 65, 68 | 85, 88, 90 | 110, 113, 115 | 128, 130 |
| 42 | 83, 85, 88 | 105, 108, 110 | 130, 133, 135 | 148, 150 |

The longest matching prefixes at each smaller budget give a counterexample to stopping verification early. Clock numbers start at zero. The witnesses below use delay 21. Add 20 to each selected clock for delay 42.

| Permissions | Example | First difference at delay 21 | At delay 42 | Missing on candidate |
| ---: | --- | ---: | ---: | --- |
| 0 | none | 69 | 89 | VALID during a stall |
| 1 | 63 | 92 | 112 | Read issue |
| 2 | 63, 85 | 117 | 137 | VALID during a stall |
| 3 | 63, 85, 110 | 132 | 152 | Read issue |

## Why the smaller search works

The [Python search](../examples/grant_search.py) replays a prefix of effective choices with single returns thereafter. It branches on the **next** enabled clock with two pending credits, up to and including the first difference. A grant on that edge may affect issuance. Later changes cannot repair an earlier sample. Each child must preserve the preceding observations and the balances through the start of the chosen clock.

For a branch choosing clock t, every earlier effective opportunity since its parent is fixed to single service. Inert permissions leave the state unchanged. Thus each schedule either has a unique next effective choice or stays at the current node. If the node has s selected clocks and f free positions, the latter class contributes C(f, k − s) schedules of size k. Free positions include inert clocks and clocks after the first irreversible difference. The histogram must sum to C(enabled, k) at every size. Each trace visits 1, 9, 30, 126 and 513 nodes at depths zero through four. Counts exclude one reference run per trace.

## Reproduce and challenge the result

Use C++17, Make, Python 3.10+ and Node.js 18+ from the project root.

```sh
make grant-search
make grant-exhaustive
build/grant-oracle 21 3
```

The first target regenerates and compares the report and browser data in memory, checks every subset through the [lookup](../examples/grant_lookup.js) and exercises the controls. Python audits representative C++ runs using the event calendar, credit ledger and signed product reconstruction. The second target adds a [C++ enumerator](../tests/grant_oracle.cpp) with a separate observer and no pruning. It finishes every candidate and compares the first difference for **each schedule** against the lookup. The last command prints the three-permission histogram. Of 57,155 schedules, only 27 make it to clock 132 and all 27 fail there.

Both paths use the same C++ accelerator. Agreement checks the search and classification, leaving shared model errors possible. The reduction in run count gives no wall-time estimate. These bounds apply only to the stated synthetic inputs, masks, delays and interface. RTL timing, area and physical performance remain unmeasured.
