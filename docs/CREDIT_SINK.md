# When credit returns stall

[ArrayScope](../README.md) · [Offline replay](../credit-sink.html) · [Sweep data](../examples/credit_sink.json) · [Registered return baseline](RETURN_CREDITS.md)

A read consumes a queue credit. Even after memory releases the entry, the issuer cannot reuse it until it learns about the release. What happens when the return channel opens only once every four clocks?

![Result and idle clocks by return capacity and service width](../examples/credit_sink.svg)

With room for two pending credits, accepting two per grant instead of one reduced the sum of clocks to the result by **15.21%**. A separate case took **one clock longer** because the next read still needed a busy transaction ID. A free entry and a reusable ID are separate requirements.

## Try it offline

Download the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip), extract it and open `credit-sink.html` next to its `examples` directory. No server is needed. Select **Batching** and step from clock 30 to 31. Both issuers make a reservation at 30. Only the wider path has a spare credit to use at 31. The result moves from 162 to 110 clocks.

To rebuild the model and check the data, use a C++17 compiler, Make, Python 3.10+ and Node.js from the project directory.

```sh
make test
make credit-sink
```

The second target recomputes the sweep, regenerates the six baseline pairs and four [reduced comparisons](BURSTS.md) and chart in memory, checks them against the committed files and exercises the viewer. To inspect the wider **ID conflict** trace alone, run the following after building.

```sh
echo '2 42 1001 0 1 pool double 20 1 11 1 lend_buf_fb1 3 2 extra 9 mesh shift 0 oldest 3 2 shape 3 9 3 0 sink 2 2 10010' | build/watch --sideband --slow-read 0
```

Change the suffix to `sink 2 1 10010` for its partner. The replay includes both commands and the signed product for each pair. Trace clocks start at zero. The final `end` line reports the elapsed clocks to publication, even if the log continues through a drain before that line.

## Edge contract

For a shaped request with registered feedback (`_fb1`), append `sink C W MASK` before optional operand data. The pending limit C is 1 through the read depth D (at most four). The service width W is 1 through C. The binary grant mask repeats from clock zero, contains 1–64 digits and must include a one. Omission selects `1 1 1`. The same-edge mode (`_fb0`) keeps its original behavior.

1. On an open edge the issuer samples up to W old pending credits and may spend them immediately. This is a count sampled under an enable. Receiver READY independently governs data delivery.
2. Memory can record at most one new release in the space left after service. It first becomes visible on a later open edge. A full counter can drain and refill on one edge.
3. With no room, withhold any original offer that would need to release a credit. There is only one release source, so a held offer cannot lose its reserved space to a competing release. Replay copies need no new credit.
4. A direct queue and a stage counted against D release on take or drop. An extra stage releases on admission. That stage may drain a previously admitted reply while the counter is full, even if it cannot refill.

The trace prints `balance used free pending arrived` after each edge. The first three fields sum to D. Arrivals include credits spent on the same edge. Consumer resets leave the memory obligations and grant phase intact. Sampling continues across resets and after the product is ready. Idle requires recovery of all D credits.

For a period P with at least one grant, a released credit has at most C − 1 older credits ahead. Each P clocks retire up to W of those waiting, so the age of any released credit is bounded by **P × ceil(C/W)** clocks. This bound excludes the wait to release a blocked reply and gives no deadline for a complete job.

## Matched experiment

The [sweep](../examples/credit_sink.py) crosses the 768 [baseline inputs](../examples/capacity.py) with all four phases of one grant every four clocks. The inputs span two matrix shapes, four link schedules, four data widths, three READY masks, four reset pairs and both parity formats. All use three read entries, fixed tag priority and a slow first logical read. Each of the 3,072 cases runs with three return settings and three queue placements, giving 27,648 simulations and 2,762,357 checked edges.

Direct queue totals are sums over the same jobs. The tail counts clocks after publication. The age columns show maxima in clocks.

| C × W | Result | Idle | Tail | Peak pending | First release to arrival | Oldest return | Edges ending full |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 × 1 | 330,488 | 333,184 | 2,696 | 1 | 4 | 4 | 198,232 |
| 2 × 1 | 312,800 | 321,360 | 8,560 | 2 | 4 | 8 | 126,111 |
| 2 × 2 | 265,212 | 267,360 | 2,148 | 2 | 4 | 4 | 30,698 |

- **More storage** let memory release earlier but increased the total tail from 2,696 to 8,560 clocks. Results came earlier in 1,778 cases and tied in 1,294.
- **More bandwidth at equal storage** brought 1,424 results forward and tied in 1,648. Total clocks to idle fell by 16.80%. Of 59,904 credits returned, 18,245 grants carried two each.
- **Placement** mattered when the stage added capacity. The extra stage took 264,503 total result clocks at 2 × 2. When the stage shared the original capacity, all 9,216 direct and capped pairs matched on raw receiver pins and visible events after removing internal admission and local beat occupancy.

A pending counter needs ceil(log2(C + 1)) bits. Both C = 2 designs need two bits of state, but the wider path must communicate counts through two and update the available count accordingly. This comparison holds pending capacity constant. It does not establish equal gate count, clock frequency or energy.

## Where the trend breaks

These examples sit outside the matched sweep. Use the named tabs to inspect the issue and response events on a common clock.

| Replay | One per grant | Two per grant | What changed |
| --- | ---: | ---: | --- |
| ID conflict | 195 | 196 | At 185 the wider path has two free credits but waits for ID reuse. Its last read issues at 191 instead of 188. Both become idle at 196. |
| Timed delay | 68 | 83 | Only the wider path issues read 6 at clock 20 and incurs a 34-clock delay. The narrower path issues it at 25. |
| Fixed read | 92 | 83 | Delay read 6 on both paths. Holding the slow read fixed reverses the comparison. |

The first pair exposes a scheduling constraint. The other two illustrate why a shared slowdown window and a shared delayed transaction answer different questions.

## Checks and limits

The [independent checker](../verify/return_credits.py) tracks reservations by ID and schedules each release into the earliest available future grant slot. It checks every sample against those bookings, including same-edge spending and late returns. The [software reference](../verify/watch.py) reconstructs releases from occupancy changes. The [batch runner](../examples/return_credits.py) also checks operand bytes, signed products, publication and drain.

[Directed tests](../tests/test_credit_sink.py) cover 104 short mask and configuration combinations, malformed settings, corrupted balances, overflow and missing final returns. In **Two resets**, service and refill coincide at 7, then resets at 8 and 9 preserve pending credits. Both products are −27,880. With 63 closed clocks per 64 and C = 4, widening from one to four reduced the longest observed return age from 255 to 63 clocks.

All results use synthetic inputs and software models. Periodic grants, one release source and the small queue bound limit the conclusions. RTL equivalence and hardware performance remain unverified.
