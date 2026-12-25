# Does a second spill bank shorten recovery?

[ArrayScope](../README.md) · [Offline comparison](../duplex.html#banks) · [C++ memory model](../src/posted.hpp) · [Replay and fault injection](../examples/spill_banks.py) · [Sweep results](../examples/bank-sweep.csv)

A reset can invalidate an operation after memory has accepted its write. The old write still lands. Reusing its address too early can corrupt the next job's partial sum.

The optional `--posted alternate` policy gives consecutive jobs separate address ranges. In the example below this saves **eight recovery clocks**. With two resets, a new store can shift a slow memory response onto the final read and make recovery **63 clocks longer**. Keep the original `address` policy as the baseline.

![The replacement writes to bank 1 at clock 16 and reads it back at 20 while the old store remains outstanding until 25.](../examples/banks.svg)

## Run the experiment

Use a C++17 compiler, Make, Python 3 and Node.js in the project directory.

~~~sh
make bank-check
python3 -B examples/spill_banks.py --delay 18
python3 -B examples/spill_banks.py --delay 12 --second 9
python3 -B examples/spill_banks.py --delay 64 --second 17
python3 -B examples/spill_banks.py --delay 64 --second 17 --constant
make bank-sweep
~~~

The first target checks the simulator, the offline data, the viewer and a deliberately faulty temporary build. The last reruns all 4,352 paired comparisons and checks the CSV. Each transfer record lists issue clock, response clock, job number, operation, physical word index and signed value.

Extract the ZIP and open [duplex.html](../duplex.html#banks) locally. The three presets cover the examples above with repeating delays. Move the delay slider to inspect 192 pairs of C++ traces. To rebuild the data and snapshot, run `python3 -B examples/spill_banks.py --write` and `node tests/spill_banks.cjs --write`.

## Storage and timing contract

The accelerator computes a two-term signed dot product in two passes of depth one. A and B occupy one byte each, and two posted request slots reserve 16 payload bytes. With 18 bytes of tile scratch, the first product must spill. The two policies use the same scratch, queue depth and single response lane.

| Policy | External partial-sum capacity | Address of logical word j |
| --- | ---: | --- |
| address | 256 × 32 bits = 1 KiB | j |
| alternate | 512 × 32 bits = 2 KiB | j + 256 × (accepted resets mod 2) |

Each range covers the maximum 16 × 16 output tile. The scalar example touches only one word per range. The second range costs 1 KiB of modeled external capacity and a bank selection bit. In the trace, W, R, H, J and spill responses use physical word positions. Output positions remain logical. Address separation adds no ports. The model does not estimate physical area, power, clock rate or selector delay.

A reset takes precedence over a response on the same clock. It changes the active bank even if no new request has issued. Already accepted requests keep their physical address and cancellation state. A pending write blocks requests to its word through the response edge. Output transfer waits for all responses, including those from cancelled jobs.

## Three cases to inspect

**Overlap.** At clock 7 job 0 writes 2 × 5 = 10. Reset at 8 replaces it with (−128 × 127) + (127 × 127) = −127. With repeating delays of 18, 1, 1 clocks, the first store completes at 25. One bank forces the next store to wait until 26 and the output transfers at 34. Two banks allow the store at 16 and the load at 20. The read returns −16,256 at 21. The output transfers at 26. Subtracting the reset clock gives 26 versus 18 clocks.

**Wraparound.** With resets at 8 and 9 and delays 12, 1, 1, job 2 uses bank 0 again. The old write completes at 19. The protected store issues at 20 and the load returns −16,256 at 25. The [fault injection](../examples/spill_banks.py) removes the dependency check for cancelled stores in an isolated build. The new write issues at 17 and completes at 18. The old value 10 overwrites it at 19. The load returns 10 at 22 and the faulty sum is **16,139**. The history checker rejects the conflicting issue at 17, while the operand check independently rejects the read at 22. Bank parity alone cannot identify the owner.

**Latency reversal.** With resets at 8 and 17, the middle job tries to store 11 × 7 = 77 at 16. With delays 64, 1, 1, one bank blocks this write until the job is cancelled. Two banks accept it. The final job now issues the fourth memory request for its reload instead of the third. That request takes 64 clocks instead of one. Both reloads start at 76, but the outputs transfer at 80 and 143 respectively. With all delays fixed at 64 the two outputs both transfer at 204.

## Measured in model clocks

The first reset is at 8. For each delay D from 1 to 64, test either no further reset or every second reset at 9 through 24 inclusive. Each accepted spill request advances the latency sequence, even when subsequently cancelled. The acknowledgement mask repeats from clock zero. A 0001 mask enables responses at 3, 7, 11 and so on. Other ports and the output consumer are always ready. Both controllers accept all specified resets and finish with −127.

| Acknowledgements | Delays | Resets | Faster with two banks | Equal | Slower | Clocks saved, min to max |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | D, 1, 1 | 1 | 56 | 8 | 0 | 0 to 8 |
| 1 | D, 1, 1 | 2 | 16 | 588 | 420 | −63 to 2 |
| 1 | D | 1 | 56 | 8 | 0 | 0 to 56 |
| 1 | D | 2 | 16 | 1,008 | 0 | 0 to 7 |
| 0001 | D, 1, 1 | 1 | 52 | 12 | 0 | 0 to 10 |
| 0001 | D, 1, 1 | 2 | 1 | 591 | 432 | −64 to 4 |
| 0001 | D | 1 | 56 | 8 | 0 | 0 to 56 |
| 0001 | D | 2 | 10 | 1,014 | 0 | 0 to 8 |

The [Python reference](../verify/split_k.py) computes prefix dots and schedules responses separately from the C++ backing store. The [history checker](../verify/recovery_history.py) reconstructs address ownership from grants and completions. The experiment also checks the first product of every accepted write and read against its job's operands. [Boundary tests](../tests/test_spill_banks.py) cover the last bank word, 256 resets, a shared response lane and a one-slot queue.

These synthetic cases isolate sensitivity to request order. The counts depend on the chosen grid and are not workload probabilities. The same delay sequence can apply to different logical requests. A comparison with delays tied to job and operation would separate this effect from the cost of extra traffic.
