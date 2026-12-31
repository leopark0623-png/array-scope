# When is a timer slot free?

[Offline experiment](../registered-timer.html) · [Registered queue](../src/registered_timer.hpp) · [C++ scheduler](../examples/late_feedback.cpp) · [Python experiment](../examples/registered_timer.py) · [Tests](../tests/test_registered_timer.py)

The [original timer FIFO](TIMER_FIFO.md) retired a word at the same edge that released its slot. Adding a register separates those events. If a stalled output retains slot 0 as its identity while a new capture reuses slot 0, the wrong response can pass the ownership check.

This experiment connects the queue directly to the C++ pause controller. Each clock advances the timer port, including pauses and reset edges. The scheduler uses duration tables from the signed matrix simulator. It sees a reading only on an accepted live transfer.

## A five-edge witness

Open the experiment after extracting the ZIP. In **Inside one slot**, step from edge 2 to 3. The table shows state after each edge. The short example compresses the time between client requests.

| Edge | Input | FIFO slot 0 | Output register | Live owner |
|---:|---|---|---|---|
| 0 | Capture 10,986 | 10,986 | Empty | Slot 0 |
| 1 | Reset with ready high | 10,986 | Empty | None |
| 2 | Capture 10,832 | 10,832 | 10,986 | Slot 0 |
| 3 | Ready | Empty | 10,832 | Register |
| 4 | Ready and deadline | Empty | Empty | None |

In **Move**, loading the register releases the slot. At edge 3 the old reading drains without reaching the new client. The live reading shifts into the register and takes ownership. Only the old register contents can retire on a given edge. A live word first loaded on the deadline is too late.

In **Reserve**, the register holds a copy. The queue head remains allocated until the receiver accepts that copy. With only one slot the capture at edge 2 is lost. This policy is safe but can miss a useful reading.

## From a register to 64 matrix jobs

Select **Reuse a slot**. The synthetic calendar begins at phase 1,854. A cancelled attempt switches after jobs 49 and 50. The live batch switches after jobs 35 and 56. Each cancelled attempt resets one edge after sampling job 51, then waits for the same launch phase. Ready is low until age 1 of the final capture, except on reset edges where reset has priority.

| Design | FIFO slots | Distinct words possible | Reading used | Last pause | Final batch clocks |
|---|---:|---:|---:|---:|---:|
| Reserve | 1 | 1 | Missing | 55 | 58,942 |
| Move | 1 | 2 | 10,832 at age 2 | 59 | 58,754 |
| Reserve | 2 | 2 | 10,832 at age 2 | 59 | 58,754 |

The 188-clock saving comes from usable storage. **Match capacity** shows the third row alongside the second. The model counts 16 data bits and one tag bit per physical word, including the output copy. Move with one slot uses 34 such bits and Reserve with two slots uses 51. These logical counts exclude control, pointers and implementation overhead. The C++ arrays reserve the maximum size. No synthesis or hardware speed estimate follows from these figures.

Select **On the deadline**. Three stale words consume service at ages 3,678, 3,686 and 3,694. Move delivers the new reading at 3,702, the completion of job 55. **One clock late** pushes delivery past that decision. The expired response drains without changing the provisional pause.

## Why matching capacity works

Represent all distinct replies in order and mark whether the oldest is visible. A live request, if any, is the youngest. Reset cancels that request and freezes the transport for the edge. Otherwise both layouts retire the same visible word if ready, revoke ownership on expiry, and stage the oldest remaining word if the register is empty. Only then can a new capture enter.

With D slots, Move can hold D + 1 distinct words. If any old word remains at admission, one is already staged. Reserve with D + 1 slots counts that same word against its queue. Both reject a new capture exactly when D + 1 distinct words remain. The inserted word cannot be offered immediately. This preserves order, visibility and ownership from an empty start, provided there is one live request, no bypass and identical service. This reasoning depends on permitting simultaneous retirement, reload and capture.

## Results

Each row compares the same number of FIFO slots. R means Reserve and M means Move. The controller uses a reading of at most 10,861 to move the pause to 59. Missing or expired data keeps 55.

| Slots | Pairs | Admitted R / M | On time R / M | M faster | M slower |
|---:|---:|---:|---:|---:|---:|
| 1 | 302 | 80 / 134 | 72 / 104 | 16 | 0 |
| 2 | 302 | 134 / 190 | 104 / 136 | 16 | 0 |
| 3 | 302 | 190 / 246 | 136 / 168 | 16 | 0 |
| 4 | 302 | 246 / 302 | 168 / 200 | 16 | 0 |

The 1,208 pairs cover both switch directions, zero to four cancellations, service intervals of 1, 2, 4 or 8 clocks and distinct openings near capture and expiry. All 906 comparisons of Move at depths 1–3 against Reserve with one more slot match across all nine reported fields. The offline page shows a subset for the 35/56 final batch. The schedule totals exclude earlier attempts. This directed sample cannot estimate a production speedup.

## Reproduce

Run at the project root with Make, C++17, Python 3.10+ and Node.js 18+.

```sh
make registered-timer-check
python3 -B examples/registered_timer.py
printf '%s\n' '1 0 0 0 10986 0 0 1 1 -1 0 0 0 0 10832 0 0 0 1 -1 0 0 0 1 -1 1' | build/timer-fifo --move
```

Use `--reserve` for the comparison or omit the option for the original FIFO. Both registered modes use the [FIFO stream format](TIMER_FIFO.md) with a final flag for register load. Occupancy counts distinct words including a stalled output. No transfer occurs on reset. Quiet clocks can advance a word to the output.

The experiment supplies the usual flight tables to `build/late-feedback --registered`. Each following record contains depth (1–4), move flag (0 or 1), reset count (0–4), first ready age (0–5,000), stride (1–8), then two phase/a/b triples for the final and cancelled attempts. Each phase is 0–2,111 and each switch pair satisfies 2 ≤ a < b ≤ 63. Executed batches must request a job 51 reading. The nine outputs are sample, admission flag, deadline age, useful delivery age and value (−1 when absent), discarded transfers, last pause, final elapsed clocks and undrained count.

The tests walk 13,256 directed paths to exercise outgoing transitions of reachable Python reference states over a reduced alphabet. This covers the reference abstraction, without guaranteeing every possible C++ state. Seeded streams exercise threshold boundaries and counter limits. A separate service formula checks the grid. Four 64-job replays check every duration and matrix against the flight simulator and expected values. Node tests the offline controls. Run `make late-feedback-check` for the wider regression.

The model assumes exact timer samples, a single synchronous clock and a dedicated response path. It does not measure register timing, physical area, power or RTL behavior.
