# Reuse a panel after its last input

[ArrayScope](../README.md) · [Interactive timeline](../recycle.html) · [Phase counts](../examples/recycle.csv) · [All starting offsets](../examples/recycle-offsets.csv)

The last multiply in a systolic array can happen several clocks after the last input enters the array. Can the memory controller use that gap? On a synthetic 24 × 16 by 16 × 24 signed INT8 multiplication, one change to the C++ controller drops latency from **2,044 to 1,984 clocks** with the same 276 B input budget. A second example shows why issuing every possible read can backfire.

[Compare fixed-address copies](COPY.md) to test whether the saving survives a finite local bandwidth.

## Follow one tile

Download the [ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip), extract it and open the timeline. Choose **62-clock pattern**, tile 0. Move from offset 22 to 23. Clock 156 was idle. Now it accepts the next two bytes of B. Select tile 2 to see a row turn where A changes instead.

The 8 × 8 mesh holds two 128 B input panels and a 20 B stage. Tiles follow a snake path. Each transition keeps exactly one panel. The controller already knows which one the next tile needs. It uses no prediction of future memory readiness.

- In an h × w tile, row r injects A at steps r through r + K − 1. The final A use is K + h − 2. For B the final use is K + w − 2.
- At the start of the following step, invalidate only the panel the next tile will miss. Count advances, so holding the last injection never frees the slot early. A hold after that injection can use the released space.
- With K = 16 and h = w = 8, both operands finish injection at step 22. The last multiply is at step 29. Steps 23–29 can accept seven more two-byte beats while the internal registers carry the remaining products.
- A blocked read stays valid until acceptance, even if it delays a store. The original demand path fills any missing suffix. No new traffic is issued during drain.

## Account for the bytes

The model assumes zero-cycle address remapping. One implementation at the byte level is to swap the **addresses** of the staged prefix and an equally long prefix of the expired slot. The next panel can then grow into the rest of that slot. The old prefix locations become available for future staging. A whole beat must fit before an offer. Partial tiles can release a full slot, even when they held fewer useful bytes.

The [independent replay](../verify/recycle.py) writes accepted data into one fixed pool, tags each byte with its panel and position, and infers last uses from the observed boundary tokens. It checks the address permutation and reads back every valid lane, including after turns. With no remaining compute step it defers the ordinary remap through any drain. The [residency check](../verify/residency.py) independently checks input occupancy and each PE against partial dot products.

In recycle mode, trace `fill` and `stats.peak_bytes` include the next panel's bytes in both locations. In the 276 B run, the next panel reaches 34 B, including 14 B beyond the fixed stage. Before release the two full panels and stage can occupy 276 B. After release only one current panel and the next prefix remain. The `recycle` object reports the input budget, peak live payload, peak bytes beyond the stage and number of early releases. A release can happen even if no further beat fits in time.

## Compare the schedules

The shared port accepts up to two bytes per clock. Close read slots 1 and 56 and write slots 16 and 19 in each period of 62, counting from zero. These masks fall outside the [64-clock study](ENVELOPE.md). Counts include stalls in their respective phases. All jobs below have the same output matrix.

| Mesh and policy | Input allocation | Load | Compute | Drain | Store | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 6 × 6 fixed or reuse | 192 + 52 B | 440 | 416 | 1 | 1,184 | 2,041 |
| 8 × 8 fixed | 256 + 20 B | 580 | 270 | 0 | 1,194 | 2,044 |
| 8 × 8 reuse | 256 + 20 B | 523 | 270 | 1 | 1,190 | 1,984 |

The 8 × 8 mesh still reads 1,280 B and writes 2,304 B. Prefetch grows from 160 to 270 B. That moves 55 transfers out of demand service. Two fewer blocked load clocks and four fewer blocked store clocks help, while drain costs one clock. The net saving is 60 clocks (2.94%). With both channels always ready, the saving is exactly 8 × 7 = 56 clocks. The 6 × 6 stage already accommodates the full 26-clock compute window.

Rotating both masks together through all 62 offsets preserves their relative position. The fixed 8 × 8 mesh beats the fixed 6 × 6 mesh in 59 cases. With reuse it wins all 62. Relative to the **same 8 × 8 mesh** with reuse off, savings range from 46 to 62 clocks. Independent read and write shifts, different workloads and arbitrary stalls can change the result.

## Reproduce the loss

Choose **Loss on a 2 × 2 mesh**. With [this input](../examples/recycle-loss.txt), no stage, read mask `000111` and always-ready writes, the new offer at clock 13 waits through 14 and fires at 15. Stores start at 16 instead of 14. The remaining demand read lands at 24 and waits three clocks. The fixed schedule had already accepted both beats at 22 and 23. Total latency rises from **36 to 40 clocks**.

## Run from the project root

```sh
make all
python3 -B examples/recycle_study.py --check
python3 -B -m unittest discover -s tests -p test_recycle.py -v
node tests/recycle.cjs
for mode in 0 1; do
  build/arrayscope --resume 1 --cache 2 --order snake --size 2 --stage 0 \
    --bandwidth 2 --read-ready 000111 --recycle "$mode" < examples/recycle-loss.txt
done
```

The [generator](../examples/recycle_study.py) rebuilds both tables and embeds the recorded timelines in the offline page. Omit `--check` to write them. The [tests](../tests/test_recycle.py) compare every bus clock at all 62 offsets with a Python service calendar, exercise clipped tiles and held offers, and inject incorrect bytes and offsets into replay.

Use `--recycle 1` only with resume mode, two slots and snake order. Reset, replacement and scripted delays are excluded. The original planner and fixed-stage studies keep their default policy. Input capacity excludes output storage, PE registers and control logic. Discontiguous addresses could require extra banks, multiplexers or copy clocks. These software traces establish payload feasibility. RTL timing, area, energy and physical bandwidth remain open.
