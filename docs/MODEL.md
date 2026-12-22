# Model contract

[Back to ArrayScope](../README.md)

## Targeted phase refresh

Use `--refresh-budget N` with `--sample-at range --predict-from T` for N from 1 to 512. Omit the flag for baseline Range. A nonzero periodic probe interval or an age limit is incompatible. The trace adds `refresh_budget`. Extra waits share `defer_issue` with ordinary waits and count toward the existing 512-entry replay limit across resets. Only additional waits spend the per-generation budget. The [refresh study](REFRESH.md) specifies the observation rule, priority and reset behavior.

## Optional age limit

Add `--max-age N` to `--predict-from T --sample-at range` for N from 1 through 64. The trace gains `max_age`. Each parity uses the last accepted live sample. Its age is the decision clock minus its launch clock, including any hold. Age N is valid. A missing or older sample on either side causes immediate issue without advancing the probe counter. A deferred grant still has priority at the next eligible edge. Reset clears both samples, pending grant and probe count. Omitting the flag retains estimates until replacement or reset. See [decision costs and expiry](REGRET.md).

## Interval feedback

Use `--sample-at range` with `--predict-from T` under the same constraints as the scalar modes below. Each training row is `[accept_clock, issue_clock, low, high]` with inclusive raw flight endpoints from 1 to 64. The comparison clips both endpoints to seven. The decision uses the current parity's lower endpoint and the opposite parity's upper endpoint. See [the receiver model and two-future experiment](RANGE.md). Reset clears prediction and preserves the outstanding wire history until cancelled replies drain.

## Measuring a read under backpressure

With `--predict-from T`, the scalar modes are `--sample-at accept` (default), `offer` or `clear`. The last two latch the first visible age and update only on acceptance. Clear rejects an age above one if the preceding clock completed a transfer, including a stale drop. The two new modes emit `sample_at` and a `training` list in transfer order. Each row is `[accept_clock, issue_clock, age]` for a live transfer issued at or after T. Zero preserves the current estimate and positive ages saturate at seven. A reset invalidates pending observations. Existing acceptance traces retain their format. See [the sampling study](OFFER.md) for assumptions and replay commands.

## Causal issue prediction

Add `--predict-from 1` to a guarded two-credit wire run with issue audit enabled. The argument is an absolute enable edge from 0 to 1,000,000,000. Earlier issues never train the policy. Reset clears learned state. Set `--probe-every 4` to issue every fourth proposed wait, or use the default 0 for pure feedback. This mode excludes echo injection and manual deferrals. Without prediction or replay, eligible requests still issue immediately.

JSON includes `predict_from` and `probe_every`. If waits occur, `defer_issue` records their absolute clocks for manual replay. The 513th wait rejects the run to keep the list replayable. See the [decision rule and experiments](PREDICT.md).

## Replay deliberate issue deferrals

Use `--defer-issue 16,19,22,25` to reproduce the decisions in [case 242](LAUNCH.md) with its matching stimulus. Supply 1–512 strictly increasing, comma-separated absolute clocks from 0 through 1,000,000,000. This requires a guarded wire run with `--lifetime`, `--wire 1 --trace 1 --inspect 1 --audit-issue 1` and their usual prerequisites.

After service and ordered collection, suppress the eligible reservation at each listed clock. The issue cursor, sequence and slot priority stay unchanged by that decision. The audit records reason `defer`, and the JSON includes the integer array `defer_issue`. Any unused clock, including a forced stall, reset or edge after completion, invalidates the run. Omitting the flag preserves immediate issue and omits the field.

## Slot priority across reset

Use `--rotate-slots 1` with a guarded wire run to prefer the slot opposite the last grant for each tag. The initial choice is slot 0. The priority survives reset, and the other slot can issue immediately when the first choice is ineligible. Enabled runs include `rotate_slots: true` in the JSON. Omitting the flag preserves the original order and format. See [slot selection and the FIFO bound](ROTATION.md).

## Observing issue decisions

Add `--audit-issue 1` to a tagged two-credit wire capture with `--wire 1 --trace 1 --inspect 1`. It adds an `issue_audit` array. Each row contains `[clock, generation, tile, diagonal, occupied, decision]`. The machine samples the current candidate after collection and before refill. A diagonal can have several bank rounds. Only visits with a pending round produce rows. Reset, planned hold edges outside the issue routine and drain without a candidate produce none.

The first applicable reason wins. `credit` means both slots are occupied, including buffered reads. `barrier` prevents speculation across a planned hold. `tag` means the generation tag still has cancelled traffic. `reuse` means no eligible sequence is available. Otherwise `issue` grants the candidate. The [Python calendar](../verify/dual.py) predicts these rows from the bank schedule, retirement order and wire restrictions. The [residency check](../verify/residency.py) compares only the portion actually reached before reset. See [matched read timing](ISSUE.md) for the source reference used in the single-round example.

## Pacing the last two original turns

Use `--echo-policy paced --reset-budget N` with the same burst inputs and counter fields as reserve. On a full-rate port with two spare grants, the arbiter can defer two queued originals to the middle of the copies. A reset during the burst ends pacing. See [read latency](PACE.md) for the exact conditions and the difference between waiting and execution time.

## Bounded interruptions

Use `--echo-policy reserve --reset-budget N` for a burst with 0 to 32 anticipated reset edges. These options must appear together. The trace adds `echo.reset_budget` and `echo.resets_seen`. The latter counts resets strictly after the saved transfer and before the final first offer. A budget overrun stops optional grants to originals. The lifetime check still applies to every copy. See [reset timing and the independent search](RESERVE.md).

## Bursts on the return port

For multiple copies of the same reply, add `--echo-count 2..16` and select `--echo-policy batch|alternate|slack|reserve|paced` (default batch). [Burst arbitration](BURST.md) defines the per-copy first-offer bound, the held winner and the original wait metric.

## One extra transfer

On a guarded wire run, pair `--echo N` with `--echo-delay D` to replay one accepted reply on the shared port. [The replay contract](ECHO.md) bounds first presentation and retains the discard decision through backpressure. The default leaves the [original guard](GUARD.md) unchanged.

## Duplicate lifetime

With `--wire 1`, use `--lifetime 1..64` and optional `--sequence-bits 0..3` to delay reuse of each reply address. A guarded event inserts the sequence before the lanes. [Timing, reset behavior and the age-five counterexample](GUARD.md) define the scope of this check.

## Finite reply addresses

Add `--wire 1` to a repeated replacement run with `--tags`, `--reset-list` and two tagged credits. The receiver routes signed bytes by tag and slot. With `--trace 1`, the [event log](WIRE.md) includes held and discarded responses through the final drain. The default `--wire 0` retains the original reference path.

## Memory outside the reset domain

[Bounded reordering](REORDER.md) extends the preloaded probe with independent mesh backpressure, per-diagonal delays and up to four reads per tag.

[Repeated replacement](SERIES.md) bounds outstanding packets by tag count and tracks late discards beyond publication.

[Two read credits](CREDITS.md) allow overlapping bank rounds within a tile and in-order collection after out-of-order returns.

[Shared returns](RETURN_PATH.md) adds a variable-latency bank port to the multi-tile stream. One obsolete packet can survive a restart.

[Late replies](LATE.md) describes the separate `build/late` probe, including tag ownership, reset priority and post-retirement drain time.

## Word boundaries

[Split writes and aligned offers](WORDS.md) add a one-fragment buffer or cut requests at the destination word boundary. The external beat and local suffix are distinct events. Check the latter before promoting a partially written slot.

## Optional bank arbitration

[Bank timing and trace contract](BANKING.md) extends explicit prefix copying with per-operand single-port banks. In this mode a stall can collect input bytes while the mesh holds. Use the grant log for physical reads and the boundary tap for injection. The input payload budget includes padded slots, stage bytes and lane latches.

## Input and output

The [CLI](../src/main.cpp) consumes whitespace-separated decimal integers from standard input. Give M, K, N in the range 1 through 128, then the M × K entries of A and the K × N entries of B in row-major order. Operands range from −128 through 127. Input and option errors exit with status 2. A completed simulation writes one JSON object to standard output.

| Flag | Default | Meaning |
| --- | --- | --- |
| `--size P` | 4 | Square mesh dimension, 1–16 |
| `--cache L` | 2 | Shared number of input panel slots, 2–128 |
| `--bandwidth W` | 8 | Transfer width in bytes per clock, 1–65,536 |
| `--stage S` | 0 | Extra staging bytes, 0–4,096. Zero disables staging. Recycling can still prefetch into a released slot |
| `--order` | row | row, col or snake |
| `--path` | omitted | Comma-separated permutation of zero-based row-major output tile IDs. Mutually exclusive with an explicit order |
| `--stalls` | 0 | 1 inserts one clock immediately before each compute step numbered 2, 7, 12, … within every tile |
| `--trace` | 0 | 1 records all cycles. The baseline cap is two million PE slots (cycles × P²) |
| `--resume` | 0 | 1 selects the port model and its own trace schema |
| `--recycle` | 0 | 1 enables [last-use panel reuse](RECYCLE.md) for two-slot snake resume without scripted delays or retention. Reset and replacement require [registered reads](BANK_RESET.md) |
| `--copy-width N` | omitted | [Explicit prefix copying](COPY.md), 1–4096 B/clock. Requires two-slot snake resume without scripted delays or retention. Reset and replacement require [registered reads](BANK_RESET.md) |
| `--copy-order` | defer | first, defer or idle. Requires a copy width. The three orders coincide without early release |
| `--read-ready`, `--write-ready` | 1 | Repeating binary masks of 1–64 digits with at least one 1, only in resume mode |
| `--delays` | 0 | 1 reads per-beat waits after the matrix data. Requires resume mode without masks, reset or replacement. See [bounded service](WAITS.md). |
| `--replace` | 0 | 1 reads a replacement problem for each requested reset. Requires resume mode, a fixed order and either a reset clock or a retained update byte trigger |
| `--inspect` | 0 | 1 samples PE registers on MAC and hold clocks. Requires resume and trace. Limit of 200,000 PE samples |
| `--tap` | 0 | 1 adds [west and north tokens](TAP.md#observation-contract) in a separate boundary array. Requires inspection |
| `--audit-output` | 0 | 1 records each accepted output byte after storage. Requires replacement and trace. See [bank audit](BANK.md). |
| `--retain` | 0 | 1 reads three problems in order (first publication, update, retry). Requires replacement and trace. Reset must follow the first commit |
| `--later-splits` | omitted | Update and retry layouts as slots:stage,slots:stage in retention mode. Same bounds as cache and stage. See [partition search](PARTITION.md) |
| `--switch-cost` | 0 | 0–4,096 idle clocks on a layout change. Requires explicit later splits or a controller update split |
| `--retry-wait` | 0 | In retention mode, 0–4,096 idle clocks after retry setup. See [unknown start offsets](BLIND.md) |
| `--capacity` | omitted | Optional fixed payload budget of 0–1,000,000,000 bytes for retention. Rejects undersized allocations before running |
| `--commit-ready` | 1 | Repeating readiness for output publication, same mask limits as reads. Only with replacement |
| `--deny-read-at` | omitted | With `--reset-after`, suppress one otherwise eligible A/B handshake at absolute clock 0–99999. The offer stays valid and port masks keep advancing. Reports `denied_read_at` in JSON. A target without an eligible input fails with exit 2. A store can have an eligible concurrent input only on split retry channels. See the [single denial experiment](DISTURBANCE.md) |
| `--reset-after` | omitted | In retention mode, cancel on the edge after exactly this many accepted update bytes. Must be positive and end on an accepted beat. Excludes an absolute reset |
| `--update-split` | omitted | Update layout as slots:stage for the retry table. Replaces later splits |
| `--read-bits` | 0 | With a retry table, record input handshakes on the first 0–6 clocks |
| `--prepare-pair` | 0 | [Prepare two actions](LOOKUP.md) with 1. Requires a nonempty read history and two table rows per history. Spend one full clock after the final sample capturing both actions. Reject reset before the pair is ready. Select the captured row by reset parity. Output `prepared` includes the even row index `base`, first usable clock `ready` and two `rows` of slots, stage, wait and any caps |
| `--retry-ports` | 1 | Requires `--retain 1` and `--reset-after` when supplied. Select 1 for a shared port or 2 for [independent read and write channels](PORTS.md) only during generation 2. The latter adds `retry_ports: 2` to the report. Earlier generations keep one port |
| `--write-priority` | 0 | Requires `--retry-ports 2`. Set 1 for [two pending offers sharing a single data path](ARBITRATION.md). The report then includes `write_priority: true`. A ready write always wins |
| `--retry-caps` | omitted | [Prefetch limits](PRESSURE.md) require a retry table and at least two retry tiles. Supply a comma-separated byte limit for each transition in execution order, for example `2,3,2,3,1`. Supply one shared row or separate all address rows with slashes. Every value must fit the corresponding stage, including unused rows. Zero disables prefetch at that transition. Limits apply to new whole beats only. Output includes the selected `retry_caps` array when enabled |
| `--repeat-after` | omitted | [Two windows](WINDOWS.md) require 1–6 read bits and a retry table. The second window starts at absolute clock P between the word width and 64 inclusive. Both windows must finish before reset. The observation adds `repeat_after`, `first` and `second`. Its `history` is their bitwise OR. No period or demand check is assumed |
| `--retry-table` | omitted | Comma-separated slots:stage:wait entries. Requires an update split and event reset. Excludes explicit retry wait and later splits |
| `--reset-list` | omitted | 1–32 increasing absolute reset clocks separated by commas. Requires replacement, two tagged credits and `--tags`. Excludes `--reset-at` |
| `--tags` | omitted | 1–4 distinct reusable memory tags for [repeated replacement](SERIES.md) |
| `--reset-at` | omitted | Single synchronous reset at absolute clock 0–1,000,000,000, only in resume mode |

A fixed schedule visits rows first, columns first, or alternates left-to-right and right-to-left on successive tile rows. A custom path can describe any full permutation. For each origin (i,j), the tile height h and width w are clipped at the output edges. All tiles use the full K dimension.

The separate [register probe](EDGES.md) starts a fresh clock domain for isolated mesh experiments. It accepts per-edge holds and different inputs after reset. Its CSV includes inactive registers.

## One multiply

Row r receives A[i+r,q] at step q+r. Column c receives B[q,j+c] at step q+c. After c horizontal and r vertical hops both meet at **step q+r+c**. Each PE holds its own signed 32-bit sum. The worst absolute bound is 128 × 128 × 128 = 2,097,152, safely within this representation. The last product arrives at step K+h+w−3, so a tile requires K+h+w−2 advancing clocks.

The mesh updates from bottom-right to top-left. Each destination reads its neighbors before those neighbors overwrite their registers. A global hold skips the entire update. The implementation checks matching operand indices, strict product order and exactly K products at retirement. A cell outside a partial tile does no work.

## Memory service

A tile needs row panel A[i:i+h,:] and column panel B[:,j:j+w]. Both lookups see the original, initially empty, shared cache. Reserve the pair together, evict least-recently used unrequested panels until it fits, then touch A followed by B. This prevents a missed A from evicting the B needed on the same tile. Each tag consumes one slot even when its panel is short.

Charge each missing panel separately at ceil(bytes / W). A costs hK bytes and B costs wK bytes. Write the output once at ceil(4hw / W) clocks. Unused transfer capacity is lost. Input traffic counts payload bytes only. By default all transfers serialize with compute. Total clocks equal load + compute + stall + store. PE use is MKN / (P² × total clocks).

## Optional lookahead

For S > 0 a single shared port can fetch missing A and B panels for tile t+1 during tile t's computation. Tile 0 always starts cold. Both operands of the current tile stay pinned. Admission uses the known next tile, the post-reservation cache tags and the known duration of the current compute window, including deterministic holds.

- The complete payload must fit the S-byte staging buffer. Its separately rounded bursts must finish before the current store. No partially staged panels, preemption, speculative reads or overlap with writeback are allowed.
- Choose both misses if they fit together. Otherwise choose the affordable panel covering more bus clocks, preferring fewer bytes on equal clocks and A on a final tie. Serve A before B when both are selected. Each read starts on the first available clock. Unselected misses wait for demand service after writeback.
- The C++ mesh and prefetch engine advance independently during a hold. Each occupied bus clock contributes at most W bytes. A staged A panel is packed by row, B by reduction index then column. The mesh reads the completed staged payload when injecting that operand. Ordinary hits and demand reads use the immutable input matrices with modeled service latency.
- Staged bytes stay allocated through the store. At the next tile boundary, an ideal zero-cycle remap moves them into the newly reserved cache slots, releasing the stage. LRU ordering and miss counts are unchanged for a fixed path. The model does not charge for remapping, banking, address generation or lookahead control.
- The memory budget beyond the original L cache slots is S payload bytes. At most two panels can be staged. Cache payload capacity is bounded by L × P × K bytes. Host container allocation is separate from modeled storage.

With staging enabled, the JSON adds `stage`, `peak_bytes`, `hidden` (read clocks covered by computation or holds), and an ordered `transfers` log. Every transfer has a half-open [begin,end) service interval, destination tile position, panel A/B/C, payload bytes and an early flag. Requests issue at begin and complete at end. A and B are reads, C is a write. An early read names its future consumer. The ordinary trace still describes the foreground engine. For a given clock, at most one transfer covers it. A read may coincide with a MAC or hold only if early. `stats.load` counts exposed reads. Raw read service takes `stats.load + hidden` clocks.

## Resumable port

Use `--resume 1` for all rules in this section. By default with S = 0 the consumer requests every miss on demand. With S > 0, a one-tile lookahead controller may retain a prefix of either or both panels. The fixed tile route and cache hit decisions come from the original cold-cache model. Input matrices are immutable. On a hit the mesh consumes the [retained INT8 panel](CACHE.md) from the current attempt. Use `--inspect 1 --trace 1` with `--resume 1` to record occupancy and mesh registers. On a miss it consumes a complete packed byte vector assembled from accepted beats.

1. At a tile boundary remap staged prefixes into the demand slots in zero modeled time. Fill remaining misses in A then B order. Steps cannot start until both operands are complete.
2. On each compute or hold clock offer at most one beat of the next tile's missed inputs. Issue A first. The next beat contains min(W, remaining panel bytes). The whole beat must fit the remaining stage space. With recycling, the expired input slot adds one panel of capacity after its last injection. Never skip over a beat that cannot fit. Ignore future ready signals and future holds.
3. A valid offer owns the port until accepted, including the final short beat. At absolute clock t, use bit t modulo mask length, starting at the left, of the relevant ready mask. Accept on valid AND ready. Read data arrive on that same edge. A blocked offer keeps its panel, target, offset, bytes and early flag. A hold freezes the mesh only.
4. On a shared port, end compute by draining a blocked offer to acceptance. Start no more reads during drain or store. Write the clipped tile in row-major order, four little-endian bytes per signed INT32. Beats may split words. Reassemble output from accepted bytes only. The stage remains allocated through the final store.
5. Reset has priority over every action, even a ready transfer. Consume one idle reset clock and cancel the offer. Clear staging, cache state, mesh and partial writes. A previously committed result survives. By default replay the same problem from tile zero with the original absolute mask phase continuing. An edge after completion has no effect. With `--replace 1` the [transactional sink](RECOVERY.md) starts a different problem after reset and requires a separate commit before publication.

**[Fixed addresses](COPY.md).** A copy width replaces zero-clock remapping with a single writer per slot. Local moves can overlap store clocks. Unfinished moves insert `copy` clocks before the next tile. The optional per-frame `copy` object records the destination offset and bytes. The top-level `copy` summary separates direct bytes from locally moved bytes.

**Split retry.** With `--retry-ports 2`, C starts immediately after compute. A held prefetch continues on the read channel. Allow new prefetches during stores under the same limits, including the final write clock. The store frame describes C. Only when a read is valid does it also contain an `input` object with `panel`, `target`, `offset`, `ready` and hex `data`. This is always an early read in the same generation. By default each channel accepts independently. Both payloads count toward the trace limit. The reported fill includes any input accepted on that clock. Two blocked offers count twice in `blocked`, while time advances once. After the last tile write beat, drain any remaining held offer without starting another before remapping the stage. Commit remains separate.

**Write priority.** When enabled, at most one beat transfers on each clock, including short final beats. A waiting write leaves the path available. When both masks permit service and C transfers, the nested `input` has `contended: true` and `ready: false`. It retains its bytes until granted. All other nested offers have `contended: false`. A masked or contended input cannot be the target of `--deny-read-at`. An injected denial suppresses an otherwise granted read. Its absolute clock is recorded in `denied_read_at`. The nested `ready` field describes final acceptance after arbitration and injection.

**Storage.** The extra payload budget is S bytes beyond the cache. A held beat also requires a stable source or holding register of up to W bytes. As an example of control cost, two prefix counters need 2 × ceil(log₂(PK + 1)) bits. For P = 4 and K = 8 this is 12 bits. A separately registered offer would also need a valid bit, an early bit, a panel selector, a tile position and a byte offset. These estimates exclude physical banking, address logic, LRU and host allocation. No synthesis results are implied.

**Retained output.** The [three-job protocol](RETENTION.md) adds `initial`, final `c` and a `footprint` summary. Use [the retention checker](../verify/retention.py) for the [three-job examples](../examples/retain_study.py) and [the original store checker](../verify/stores.py) for two-job replacement. Output byte auditing is optional.

**Changing layouts.** With explicit later splits, `cache` and `stage` describe the first job. `splits` contains all three pairs and `switch_cost` gives the penalty per change. The largest combined input allocation across jobs determines admission. Reset can interrupt a switch. The newly selected layout is the reference for the retry.

**[Observed retry](FEEDBACK.md).** A table contains 1–256 entries with the usual layout and wait bounds. Its length must equal 2^bits times a modulus from 1 to 128. The address is the binary read history (oldest first) times this modulus plus the reset clock modulo that modulus. All entries count for payload admission. The JSON includes the trigger count in `reset_after`, the actual clock in `reset_at` and the chosen layouts in `splits`. The `observation` object gives bits, history, modulus and index. Lookup adds no separate clock by default.

**Deliberate retry delay.** A positive `retry_wait` appears in JSON when configured. Only generation 2 pays the delay. Each `wait` clock advances the masks with no active offer, empty input storage and the original result visible. If the update commits without reset, there is no wait.

**Port JSON.** The result contains `policy`, configuration, ordered tile `origins`, `stats`, output `c` and an optional port trace. The input file supplies the original matrices. Each frame has a zero-based `cycle`, foreground `tile`, `phase` (load, mac, stall, drain, store, copy, switch, wait, commit or reset), mesh `step` and staged `fill` after the edge. The offer fields are `valid`, `ready`, `panel`, `target` (route position), `offset`, `early` and `data` (hex bytes in transfer order). Idle uses panel `-`, target −1 and ready false. Trace limits are 100,000 clocks and 2,000,000 offered bytes including repeats. Disable tracing for larger cases.

Statistics include aborted attempts. Read, write and prefetched bytes count accepted transfers. The peak counts prefetched payload, including bytes in a recycled slot when enabled. `resumed` counts incomplete nonempty panels promoted to demand service. `blocked` counts unaccepted valid offers. `drain` includes the final acceptance clock. These counters can overlap compute or each other, so they cannot be summed for latency. The original planner below covers serial and whole-panel operation. The [resumable scheduler](PHASE.md) adds clock phase to its state. Repeating readiness can make the same remaining route cost different amounts at different absolute clock phases.

## Search objective

The planner memoizes the best suffix for a bitmask of remaining tiles and the ordered cache tags. These determine all possible future costs. For each next tile, add the two panel transfer delays minus hidden clocks to its best suffix. The two newest tags always identify the preceding tile, whose shape determines the available window. The empty cache at the root has no such window. Compute and store costs depend only on the tile set. Deterministic holds also have a constant total across permutations. With staging enabled, holds can change admission and the optimal order. Pass the same stage and stall settings to the planner and simulator.

The optimal path minimizes the tuple (load clocks, input bytes, tile sequence) lexicographically. Tracking only the set of resident tags loses eviction order. Counting only cache misses loses panel sizes. Optimizing only bytes loses per-transfer rounding. The search is exponential and capped at eight tiles. If all distinct tags fit, row order already achieves the compulsory traffic lower bound. This shortcut minimizes time only in the serial model. With overlap, the search still runs because the first cold tile and subsequent windows affect timing.

## Trace conventions for the two original modes

The JSON includes the configuration, input matrices, result C, statistics, tiles and an optional trace. Each tile reports its origin, extents, hits and half-open clock interval [begin,end). Phases are `loadA`, `loadB`, `mac`, `stall` and `store`. A frame identifies the zero-based cycle and tile position. Its step is −1 outside computation or holds.

The flat row-major cell array contains [q, a, b, sum after this product] for each active multiply. A null slot records no update. During a hold the viewer carries the previous sum forward. At the next tile boundary all sums start from zero. The example generator labels the planner's custom replay as `optimal` only after checking its path, timing and memory statistics against the analytical plan.

## Inspecting a retained retry

[Mesh replay](PINS.md) uses the existing stream trace and inspection together. A successful initial commit changes the generation even without a reset. The update and retry have independent cold caches and may use different slot counts. During a retry store, the top-level handshake belongs to the write. Read acceptance comes from the nested input, which can remain held into drain. Only MAC and stall edges have inspected registers. A replay inserts an explicit local clear per observed tile and records its bus clock as null.

## Registered bank reads

[Reset and replacement](BANK_RESET.md) invalidate the local packet, lane latches, split suffix, uncopied prefix and provisional output before any handshake. In this mode a replacement uses the same dimensions. The optional `cancelled` object reports the packet issue clock and invalidated prefix and suffix lengths.

[Response timing](RESPONSES.md) specifies the optional `--response serial|elastic` return register and `--response-ready` mask. A trace row can simultaneously retire the current packet in `response` and issue another in `grants`. With one credit, a blocked current response prevents issue. With [two credits](CREDITS.md), an unused slot can accept a new request while the return port is blocked. The `responses` summary separates local backpressure from external bus stalls and lists the additional payload capacity in bytes.
