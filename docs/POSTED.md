# When a faster store costs twelve clocks

[ArrayScope](../README.md) · [Explore the timing boundary](../posted.html) · [Download ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip)

A posted store releases the merge registers when the request is accepted. The partial sum can still be in flight when the next pass needs it. A controller that forwards only pending stores loses that shortcut as soon as the acknowledgement arrives. Keeping a clean copy in an idle slot removes this particular timing cliff.

## Reproduce it

Extract the ZIP and open `posted.html` locally. Switch between **Just before** and **Same edge**. To regenerate and compare the data, use Make, C++17, Python 3 and Node.js in the project root.

```sh
make posted-check
python3 -B -m unittest discover -s tests -p 'test_posted.py'
echo '1 2 5 1 22 1 1 1 -1 1 2 3 1 2 3 4 5 6 7 8 9 10' | ./build/split-k --posted forward 2 4,14,1,1,12,12 1
```

The synthetic input multiplies [2, 3] by a two-row matrix containing 1 through 10 in row order. The output is [20, 25, 30, 35, 40]. Two eight-byte slots and six operand bytes consume the entire 22-byte budget. The five INT32 partial sums spill in two pairs and one short beat.

Repeat the command with 15 in place of 14. Then try `retain` in place of `forward`. The second store issues at clock 10. The third store finishes first among those two, at 14. At clock 25 the second pass needs the pair [6, 8].

| Second store latency | Retirement | Forward source at 25 | Forward clocks | Retain source at 25 | Retain clocks |
|---:|---:|---|---:|---|---:|
| 14 | 24 | External reload | 55 | Clean copy | 43 |
| 15 | 25 | Pending store | 43 | Pending store | 43 |

A read samples pre-edge state. In the first row, forwarding alone misses by one edge. An external read with twelve clocks of latency replaces a one-clock local access. In the second row, forwarding still sees the pending pair. That saves eight read bytes and twelve clocks. The last two service delays are both twelve so the surviving tail read gets the same latency even when a request disappears. The example illustrates a controller decision, not a reason to slow down memory.

## Does the extra buffer pay for itself?

The [second study](../examples/posted_study.py) fixes the data budget at 256 bytes for an 8 × 24 by 24 × 8 signed INT8 multiply. Each pass uses depth eight and all masks are open. Two panels take 128 bytes. Each posted slot costs eight of the remaining bytes, displacing two INT32 words. The [blocking reference](SPILL.md) reuses the merge registers, leaving the full 128 bytes for partial sums. All runs include the last acknowledgement and use identical matrices.

| Policy | Best slots at delay 8 | Clocks | Best slots at delay 32 | Clocks |
|---|---:|---:|---:|---:|
| Blocking | 0 | 818 | 0 | 2,354 |
| Global | 2 | 778 | 2 | 2,242 |
| Address | 3 | 640 | 3 | 1,696 |
| Forward | 3 | 640 | 3 | 1,696 |
| Retain | 3 | 632 | 3 | 1,664 |

At delay 32, three slots with retention take **29.3% fewer modeled clocks** than blocking despite moving 600 rather than 512 spill bytes. Most of the gain comes from overlapping independent stores. Retaining a clean copy saves just one more reload, or 32 clocks, versus address ordering. With 16 slots, no local sums fit and retention takes **2,387 clocks**, slower than blocking. These minima cover the tested slot counts 1–16 at one fixed depth.

## Execution contract

Append `--posted policy slots delays ready` after any [split-K](SPLIT_K.md#reuse-the-executable) and [panel queue](PANEL_QUEUE.md) options. Choose either this interface or `--spill`. Slots range from 1 to 32. Specify 1–32 comma-separated integer delays from 1 to 64 and a 1–32 digit binary ready mask with at least one 1.

- **Global** waits for all stores before each external reload and for pre-reset stores before any new spill request.
- **Address** waits only for stores to the same aligned output pair. A free slot is required for every external request.
- **Forward** applies address ordering and can consume a pending store locally on a matching reload, even at full occupancy.
- **Retain** also keeps the latest successfully completed store of this attempt in a spare slot. A newer completion replaces it. A new store to that pair or an allocation requiring the last slot evicts it. An incoming request and a completion on the same edge apply retirement before allocation. A clean copy never blocks a grant.
- [**First and unused**](CLEAN_PAIR.md) keep the first eligible completion until use or invalidation. Unused skips writes that have already supplied a merge through forwarding.
- [**Wide and guarded**](WIDE.md) extend `unused`. Both allow an eligible full pair to replace a saved tail. `guarded` defers to the saved tail if an active reload was outstanding before this edge. The rejected candidate is discarded.

Only one read can block the merge stage. Up to the configured number of reads and writes combined may be outstanding. The input masks gate external requests. A plain latency list advances with each accepted spill request across the entire job. The [logical timing option](TAIL_ORDER.md) uses the same limits with a `logical:` prefix, as in `logical:1,11`. It advances on each accepted W or R and each local K or Y. Stalls and scratch-resident groups consume no entries. The sequence repeats and restarts at the first entry on reset. Previously issued requests keep their due clocks. By default, spill responses use a lane separate from panel reads. The optional [shared lane](RETURN_LANE.md) arbitrates between the two. The spill source selects the earliest due request, breaking ties by issue ID. It holds the winner through backpressure. An acknowledgement frees a slot for the following edge. The read value is sampled at grant and returned at completion. Stores update memory at completion.

Reset takes priority over both sources, invalidates the clean copy and marks outstanding transactions stale. Old reads are discarded. Old writes still commit. No old entry can supply forwarded data. The first pass initializes all partial sums again. Because a later store to the same pair waits for its predecessor, a late write cannot overwrite a newer prefix. All outstanding entries retire before output publication, even when every reload hits locally.

### Trace and checks

The [C++ port](../src/posted.hpp) models memory and scans outstanding requests. The [Python calendar](../verify/posted.py) schedules a heap of due times using the next ready phase and derives payloads from [direct prefix dot products](../verify/split_k.py). The two paths compare every command and completion, including simultaneous events.

- The event stream retains the [split-K row format](SPLIT_K.md#reuse-the-executable). H reports a hold with reason 1 for full, 2 for address conflict or 3 for global ordering, then occupancy. The coupled executable also uses 4 for a [reply credit wait](SPILL_CREDITS.md). J reports the awaited read ID. Y and K carry forwarded and clean pairs. Z drains the remaining responses before publication. H and Z count as issue waits, as does J until its own response arrives.
- The separate returns stream uses `[clock, id, op, first_word, stale, x, y]`, with zero padding for odd tails. IDs begin at zero. The summary reports peak outstanding entries, completed transactions and stale retirements. Trace zero omits both streams.
- The driver checks four policies at 64 second-store delays plus two fixed latencies at 16 capacities each. It also injects reset at every edge of each policy's uninterrupted 3 × 7 by 7 × 3 stalled run. Those **754 replays** retire 708 stale requests. The 384 design points and reset runs cover 446,349 modeled clocks, excluding clean reference runs. [Additional tests](../tests/test_posted.py) check response ties, retirement during a panel drain, malformed options, extreme inputs and altered receipts.

This is a one-tile software model with [repeated resets](RESET_TRAIN.md) and exclusive spill addresses. Tags, comparators, control, merge registers and routing are outside the payload budget. Forwarding assumes a one-clock lookup. The model does not establish RTL timing, synthesis area, energy or device performance.
