# How much of a slowdown must a replay preserve?

[Offline comparison](../credit-sink.html#bursts) · [Search results](../examples/burst_search.json) · [Reducer](../examples/reduce_bursts.py) · [Credit protocol](CREDIT_SINK.md)

A faster credit return channel can delay a matrix product. The [original example](CREDIT_SINK.md#where-the-trend-breaks) finishes in 195 clocks with one return per grant and 196 with two. With a shorter delay, read 25 is still the first to move forward and the late ID stall persists with **one** double return. Matching the receiver waveform takes more work.

## Inspect the evidence

Extract the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip) and open `credit-sink.html`. Select **One burst**, then jump to 85, 92 and 170. All four reduction tabs use the same synthetic 3 × 9 by 9 × 3 multiplication, two resets before the first issue, three read entries, a separate staging register and a two-credit return counter. Clocks and read indices start at zero.

| Tab | Peak grants on the right | What to check |
| --- | --- | --- |
| One burst | 85 | Against width one, read 25 issues at 92 instead of 93. The last read moves from 168 to 171. Publication slips from 175 to 176. Both ports drain by 176. |
| Two bursts | 85, 128 | Against continuous width two on enabled edges, all 55 issue clocks and IDs match. At 69 and 117, READY is low on both sides but only the left side asserts VALID. |
| Four bursts | 63, 85, 110, 128 | All 55 issues and 176 receiver samples match. At 45 the pending counters differ. The bus cannot reveal every internal difference. |
| Time window | 85 | Switch from delaying logical read 0 to the existing clock-based delay windows. The result moves from 175 to 172. Both paths still compute the same matrix. |

### Why does a free slot stall?

At 170 in **One burst**, the right side has two available queue credits. The receiver also has three empty slots. Its fourth slot is busy. Each empty slot's next sequence is still protected against a delayed duplicate. The replay derives this table from issue, take and collect events.

| Tag / slot / next sequence | Last acceptance of this ID | Earliest reuse |
| --- | ---: | ---: |
| 0 / 0 / 0 | 151 | 171 |
| 0 / 1 / 1 | 159 | 179 |
| 1 / 0 / 1 | 155 | 175 |

The receiver checks incoming replies before reserving IDs. A sequence accepted at clock t becomes reusable for issue at t + 20. Collection frees the physical slot while this timer continues. Read 54 issues at 171 with ID 0/0/0. The stall protects data integrity.

## Reproduce the search

Use C++17, Python 3.10+, Make and Node.js in the project directory.

```sh
make test
make burst-search
make credit-sink
```

The search checks the saved JSON. The viewer target checks generated traces and all slider positions. To replay just the one-burst case, run the following after building.

```sh
echo '2 21 1001 0 1 pool double 20 1 11 1 lend_buf_fb1 3 2 extra 9 mesh shift 0 oldest 3 2 shape 3 9 3 0 sink 2 2 10010 burst 1 85' | build/watch --sideband --slow-read 0
```

Remove `--slow-read 0` to use clock-based delays. Replace the suffix from `sink` onward with `sink 2 1 10010` for the narrow baseline. The viewer provides both commands per tab.

The optional `burst N t1 ... tN` clause follows `sink C W MASK` and precedes operand data. List 1–256 strictly increasing enabled clocks in 0–65535 with W at least two. On listed clocks the sink may take up to W pending credits. Other open edges take up to one. Closed edges stay closed. Omitting the clause keeps width W on every open clock. A listed grant can transfer fewer than W credits. Sparse service guarantees only one opportunity per mask period, so a safe age bound is period × C.

## Search scope and safeguards

1. Sweep 72 shapes with rows and columns 1–3 and inner dimension 2–9. Try read latencies 2–42 at each shape. Keep the same first changed issue index, signed timing shift and IDs, a later publication and a reuse stall when the narrow path issues its penultimate read. Of 2,952 pairs only the original shape at 21, 22, 41 or 42 clocks qualifies. Choose the least multiply count, then the lowest latency.
2. For both the original and shortened pair, try a single peak at every open edge through the longer run. In the shorter case, 11 of 71 choices delay publication. Only 85, 88 and 90 preserve the first split and the required completion and idle times. A burst at 93 gives the same totals but first moves read 33.
3. Search subsets of the 12 actual double transfers in the full-width reference by increasing size. Compare the entire issue list, then the raw sideband receiver CSV including held offers. Stop after the first successful size. The table shows the shortened run. Each column requires the preceding checks.

| Peaks allowed | Candidates | Split and completion | All issues | All issues and pins |
| ---: | ---: | ---: | ---: | ---: |
| 1 (all open edges) | 71 | 3 | 0 | 0 |
| 2 | 66 | 11 | 1 | 0 |
| 3 | 220 | 55 | 10 | 0 |
| 4 | 495 | 165 | 45 | 1 |

The four-grant result is minimal **within the 12 original double-transfer positions**. A [follow-up search](GRANT_SEARCH.md) checks all enabled clocks and finds 54 minimum schedules per capture. The original 196-clock reference also needs four within that domain, at 83, 105, 130 and 148.

Every candidate runs with both delay rules. Ranking uses the fixed read only. Across both stages the 2,952 shape-delay pairs and 1,712 sparse schedules account for 15,232 candidate simulations and 1,332,429 edges, excluding reference runs. The Python calendar, ownership ledger, return-slot bookings and reconstructed signed products check the C++ runs. The [tests](../tests/test_bursts.py) also reject invalid schedules, a mismatched grant calendar and a false match on runtime alone.

These synthetic software traces establish a bounded protocol comparison. They do not measure silicon performance or verify RTL. The sparse schedule is a diagnostic intervention, with no claim about the area or timing cost of implementing it.
