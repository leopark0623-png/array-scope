# How small can an INT8 accumulator be?

[ArrayScope](../README.md) · [Offline explorer](../accumulator.html) · [Download ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip)

For at most 128 signed INT8 products starting from zero, **22 bits suffice** to store each exact partial sum. The catch is how to read a single bit pattern. A standard signed 22-bit read turns the largest possible positive result into a negative one.

## Reproduce the edge case

From the extracted project root, use a C++17 compiler, Make, Python 3.10+ and Node.js 18+.

```sh
make accumulator-check
python3 -c 'print(1, 128, 1, *([-128]*256))' | ./build/arrayscope22
make test
```

Look for `"c":[[2097152]]` in the second command's JSON. The default executable keeps the original 32-bit path. The compact build uses the same input, scheduling and result format. To replay the comparison without compiling, keep the extracted files together and open [accumulator.html](../accumulator.html) locally. Choose **Maximum** and inspect the final update. Then compare **Cross zero** at the same array size.

## Why the endpoint matters

A product ranges from −128 × 127 = −16,256 to −128 × −128 = 16,384. At depth k the exact sum lies in [−16,256k, 16,384k]. A conventional signed register needs the smallest w with 2^(w−1) > 16,384k because its positive endpoint is one short of a power of two.

| Products | Minimum | Maximum | Conventional signed bits |
| ---: | ---: | ---: | ---: |
| 1 | −16,256 | 16,384 | 16 |
| 64 | −1,040,384 | 1,048,576 | 22 |
| 127 | −2,064,512 | 2,080,768 | 22 |
| 128 | −2,080,768 | 2,097,152 | 23 |

All valid prefixes fit in [−2,080,768, 2,097,152]. The difference between the endpoints is strictly less than 2²². Two different sums in this interval can never have the same remainder modulo 2²².

The [compact register](../src/residue22.hpp) stores the low 22 bits after each addition. Modular addition preserves the remainder even across a change of sign. When reading a raw code r, subtract 4,194,304 only if r **exceeds** 2,097,152. Code `0x200000` therefore means +2,097,152. Its usual negative interpretation is unreachable. Hitting that positive endpoint requires all 128 pairs to be (−128, −128).

The [mesh](../src/model.hpp) checks the depth before adding and preserves the sum on a hold. The decoder stays outside the feedback addition. The top bit together with an OR of the low 21 bits determines whether to sign extend. Relative to a conventional 23-bit register, this saves only one bit per cell and may increase readout delay.

## Where the design breaks

- **21 low bits** confuse +1,048,576 and −1,048,576 even with the same left vector and depth. The [stream test](../tests/test_residue.py) produces both in one matrix.
- **Any self-contained 21-bit sum code** has too few states. Fix A to 127 copies of −128 followed by 1. The first 127 bytes of B can sum to every integer from −16,256 through 16,129 by incrementing one byte at a time. Call the negated sum q. With the last byte y, the result is 128q + y. Each interval has 256 integers and adjacent intervals start 128 apart. Their union contains 128 × 127 × 255 + 256 = **4,145,536 distinct results** at the same depth, more than 2²¹. This bound assumes the decoder has no side information about B or the history.
- **129 products** break this particular 22-bit encoding. Take 129 maximum products or 128 minimum products followed by zero. The results 2,113,536 and −2,080,768 differ by exactly 2²². The current interface rejects this depth. Bias, nonzero initial sums and wider operands also need a fresh range analysis.

## Matched stream experiment

The [generator](../examples/accumulator.py) runs both C++ builds on one square output tile at each of three sizes (1, 4 and 16), with K = 128, bandwidth 8, repeating read readiness `101`, write readiness `001` and mesh stalls enabled. Each size uses five synthetic workloads. A is all −128 except in Random. Maximum and Minimum use B equal to −128 and 127 respectively. One step below changes the final B row to −127, reducing the result by 128. Cross zero repeats 1, −2, 2, −1 down each column. Random draws both matrices with seed 32640 plus the size.

All 15 pairs produced byte-identical JSON across **9,600 stream clocks**, **256,850 sampled PE states** and **174,720 multiply-accumulates**. The [Python checker](../verify/lineage.py) checks the intermediate states. Python integer matrix multiplication checks final results. There were 273 writes of the special endpoint.

| 16 × 16 tile | 32 bits | 23 bits | 22 bits |
| --- | ---: | ---: | ---: |
| Accumulator storage in bits | 8,192 | 5,888 | 5,632 |
| Maximum, bit transitions | 65,280 | 65,280 | 65,280 |
| One step below, bit transitions | 65,024 | 65,024 | 65,024 |
| Minimum, bit transitions | 132,608 | 130,304 | 130,048 |
| Cross zero, bit transitions | 802,816 | 507,904 | 475,136 |
| Random, bit transitions | 243,848 | 229,502 | 227,908 |

For each cell, start at zero, XOR successive inspected sums, mask to each width and count set bits. Holds contribute zero. Stop before the final clear. The 23-bit column is a projection of the same sums. Each 16 × 16 run took 1,341 modeled clocks including 32 mesh holds. Frequent sign changes toggle many upper bits in Cross zero. Maximum leaves all the extra bits clear, so the same **31.25% storage reduction** saves no transitions there.

The [C++ tests](../tests/residue.cpp) check 8,388,608 prefixes of repeated operand pairs, every integer in the full interval (including unreachable holes), the constructive lower bound and the depth guard. Mixed histories, resets, clipped tiles, invalid inputs and interrupted work have separate regression tests. Mixed histories are sampled.

These counts describe logical accumulator state only. The C++ carrier is a 32-bit unsigned integer. Output traffic still uses four bytes per result. The timing model assigns no extra cycle to decoding. It excludes clock trees, wiring, combinational glitches and decoder switching. Area, frequency and power remain unmeasured. No HDL simulation or synthesis is implied.
