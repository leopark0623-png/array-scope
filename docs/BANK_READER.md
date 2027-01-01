# Reading a matrix across a bank swap

An atomic pointer change protects a single snapshot. A reader that takes four clocks can still assemble a matrix that never existed. Open the [offline replay](../bank-reader.html) after extracting the [ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip). Select the first case and step through clocks 65–67.

The [three-job fixture](RETAINED_PINS.md) publishes a 2 × 2 matrix at clock 26. When the update succeeds at clock 66, the visible matrix becomes 2 × 3. A reader starts at 64 with a one-word port. Both C++ builds use the same producer.

| Clock | Requested position | Bank fixed at first offer | Faulty selector follows publication |
|---:|---|---:|---:|
| 64 | (0, 0) | −11 | −11 |
| 65 | (0, 1) | −22 | −22 |
| 66 | (1, 0) | 33 | −9 |
| 67 | (1, 1) | 22 | 6 |

The faulty selector returns valid individual words from two different jobs. If reset cancels the update at 66, the fallback publishes a 1 × 3 matrix at 82. Following that swap while reading the second row of the old matrix instead triggers a coordinate check.

## Which edge owns the response?

The [C++ sink](../src/sink.hpp) processes the producer edge first. A new read sees a same-clock publication. An existing read keeps its original bank and dimensions from the first valid offer, even if the consumer is stalled. Producer reset cancels the pending write and leaves the published result and consumer intact. The read offset advances only when ready. The last accepted beat releases the old bank on that edge.

There are at most two occupied output banks. At publication, the pending bank becomes visible and the previous bank moves into the reader's custody if needed. A third allocation while both are occupied raises an error. The reader decodes signed little-endian words directly from the selected bank. It never consults the recorded snapshot history. The separate snapshot observer still runs as a cross-check.

## Width and backpressure

All cases below start at clock 64 with publication at 66. Ready masks use absolute clock modulo mask length. The tail counts clocks after producer completion. Held byte-clocks sum the size of the displaced bank after each edge until release. This measures how long payload capacity stays unavailable for reuse.

| Words per beat | Ready mask | Last acceptance | Tail | Held byte-clocks |
|---:|---|---:|---:|---:|
| 1 | `1` | 67 | 1 | 16 |
| 2 | `1` | 65 | 0 | 0 |
| 2 | `0010` | 70 | 4 | 64 |
| 1 | `1000` | 76 | 10 | 160 |
| 4 | `0010` | 66 | 0 | 0 |

Even the four-word case needs a stable bank. The response offered at 64 stalls until 66. Selecting a bank only when ready would deliver the new job after promising the old one. The last beat can use the displaced bank at 66 and release it immediately, so the post-edge occupancy is zero.

## Run and check

Use Make, a C++17 compiler, Python 3 and Node.js from the project root.

```sh
make bank-reader-check
python3 -B examples/bank_reader.py
```

The [Python example](../examples/bank_reader.py) sets `--reader-start` on the retained pin probe. The start is a zero-based earliest clock from 0 to 99999. A request before the first publication waits for it. A request after the last publication is rejected. Optional `--reader-width` accepts 1–16 words and `--reader-ready` takes 1–64 bits with at least one grant. Defaults are one word and always ready. Omitting all reader flags leaves the producer trace unchanged.

Each `reader.beats` row contains the clock, selected generation, published generation, starting word offset, ready bit, displaced bytes still held after the edge and offered words. Every row is valid. Consumer-only clocks after the last publication appear only in this array. Producer statistics and the existing payload accounting end at publication. The probe caps offers at 100,000 and inherits the [snapshot budget](RETAINED_PINS.md).

- The [reference](../tests/reader_reference.py) checks the independent producer calendar and matrix products before mapping packets to absolute ready slots. The [regression](../tests/test_bank_reader.py) covers all 450 combinations of start clock through publication, two reset choices and widths 1, 2 and 4. It also checks 120 seeded jobs, long stalls, equal data with different owners, trace corruption and invalid input.
- The [selector experiment](../tests/reader_fault.py) changes only the bank selection in a temporary build. Of 288 paired always-ready runs starting while job 0 is visible, 280 agree, four mix data and four hit the coordinate guard. All 288 fixed runs match the reference. Use `python3 -B tests/reader_fault.py --write` to regenerate the replay after building the probe.
- The [allocation test](../tests/reader_lifetime.cpp) tries to reuse a bank after each edge from publication onward. It checks 255 nonempty eight-bit masks × 12 swap clocks × 3 widths, including the signed 32-bit endpoints.

These are synthetic software runs with one consumer request and a dedicated read path. Width is a model parameter. There is no shared-port contention, physical memory mapping, external RTL timing result or continuous producer queue. The replay controls are tested with a mock DOM.
