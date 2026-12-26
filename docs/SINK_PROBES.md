# A reset can reach the port and still corrupt a byte

The reset log says the right thing. The final matrix is correct. The receiver even accepts the right bytes on the right clocks. Can the transmitter still violate the interface contract?

[Choose probes offline](../sink-probes.html) · [C++ transmitter](../src/coupled.hpp) · [Experiment](../examples/sink_probes.py) · [Selector](../verify/sink_probes.py) · [Tests](../tests/test_sink_probes.py)

## See the failure

Extract the [project ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip), open `sink-probes.html` and select **Stalled byte**. A temporary variant of the C++ model selects byte zero on the reset edge even when it should retain its current byte index.

| Edge | Reset | Ready | Byte index | Control | Injected |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 11 | 0 | 1 | 0 | 0x21 | 0x21 |
| 12 | 0 | 1 | 1 | 0x00 | 0x00 |
| 13 | 1 | 0 | 2 | 0x84 | 0x21 |
| 14 | 0 | 1 | 2 | 0x84 | 0x84 |
| 15 | 0 | 1 | 3 | 0x00 | 0x00 |

The registered word is 0x00840021, least significant byte first. The live receiver keeps its position through reset. At 13 the offer must already be correct and must remain stable until accepted. Sampling only accepted transfers hides the error. D2 changes on this edge because 0x84 XOR 0x21 equals 0xA5. Selecting D1 alone misses it.

## How many extra signals?

![Four wires distinguish all 122 hidden changes in A and B but miss four of eight targeted inputs](../examples/sink_probes.svg)

Start with **Minimum for A + B**. The selected D1, D2, D5 and D7 detect every hidden difference in the first two workloads. Choose **Find missed case**. A third input family changes only one data bit per test. The first counterexample accepts 0x03 instead of 0x02 at edge 12. Adding D0 catches it. Use **All data bits** to catch the remaining cases.

The experiment holds the existing [AS2 request, port and reset log](ISSUE_PLAN.md) fixed as the starting instrumentation. This log includes the competing client's sink. It omits the trace reader's byte output. Each new probe is a raw binary signal sampled on every clock and compared with a synchronized control.

### Two workloads and three fault models

The [driver](../examples/sink_probes.py) runs two eight-descriptor workloads. B changes the first seven shapes and preserves the final matrix job. Each run places one reader reset at an edge from 0 through 91. The eight-word ring has no input stage. Two tags share the port with two competing reads. Trace first and retry delays are 3 and 7 clocks. The request calendar is always open, the return mask is 10000 and the trace receiver repeats 1011.

The driver compiles three separate copies in a temporary directory. Each change targets a single expression or rule. The original model remains intact.

| Injected behavior | Paired runs | Different sink samples in this many runs | Also visible in AS2 | Hidden from AS2 |
| --- | ---: | ---: | ---: | ---: |
| Restart a retained word at byte zero | 184 | 64 | 22 | 42 |
| Carry the old index into a retried word after discard | 184 | 64 | 48 | 16 |
| Select byte zero on reset while keeping the correct index | 184 | 64 | 0 | 64 |
| Total | 552 | 192 | 70 | 122 |

In the other 360 pairs the change has no effect on the sampled sink. The 122 hidden cases have identical AS2 files, including reset, issue times, grants and replies. Of these, 106 change the accepted byte or transfer time. The remaining 16 differ only while stalled. All pairs have equal matrix results and equal recording lengths. The [independent receiver](../verify/trace_link.py) checks little-endian bytes against packed input shapes and the configured reset contract. The generator requires its first error to coincide with the first changed beat.

### Exact search and its limit

Each edge maps to 13 binary signals, with zero on every line when idle. They are D0–D7, two index bits, last, valid and fire. For each hidden case, XOR corresponding edge samples and OR the differences across time. A candidate selection must intersect every case's difference mask. This is a minimum hitting set problem. Searching subsets by increasing size gives all minima at the first feasible size. A separate regression enumerates all 8,192 masks.

| Hidden cases used for selection | Minimum raw wires | Number of minimum sets |
| --- | ---: | ---: |
| A (61) | 3 | 2 |
| B (61) | 2 | 1 |
| A and B (122) | 4 | 4 |
| A, B and single-bit challenges (130) | 8 | 1 |

For each challenge, change only the first descriptor and inject the byte selector error at edge 12. The first two bytes encode M and K. When K is divisible by 8 they are M and K/8. For D0 use M=3 and K=16. For each bit i from 1 through 7 use M=1 and K=8 × (1 + 2ⁱ). Set N and depth to one. The resulting pair differs solely on Di at one clock. This proves that omitting any data wire leaves one challenge invisible, even with all five control wires. The regression also checks that eight data bits suffice for this particular collection.

## Run it

Use Make, C++17, Python 3.10+ and Node 18+ from the project directory.

```sh
make sink-probes-check
python3 examples/sink_probes.py --case base mux 13
python3 examples/sink_probes.py --case bit mux 7
```

After the build, each case command compiles the selected mutation and prints JSON including both full beat histories. Each beat contains index (−1 for idle), byte, last and fire. Choose `base` or `other`, then `restart`, `carry` or `mux` and an edge from 0–91. For `bit mux` the last argument is the bit number. The offline view stores every difference and nearby context. To regenerate the fixtures deliberately, run `python3 examples/sink_probes.py --write` and `node tests/sink_probes.cjs --write`.

These synthetic tests quantify detection for specific temporary software changes. They do not measure defect prevalence or verify RTL. The objective counts raw sampled wires only. It excludes the control reference, capture memory, routing cost and extra logic such as parity. Detecting a difference somewhere in a run does not necessarily identify its cause or its earliest edge.
