# A correct matrix can hide a reset error

Open [Receiver replay](../observed.html) from the extracted [ZIP](https://github.com/leopark0623-png/array-scope/archive/refs/heads/main.zip). Select **Reset 98** and jump to **First difference**, then **First acceptance**. Both runs publish −16,256 on clock 113. Only the second run carries permission from the cancelled job into the replacement. Change to **Reset 105** to see that same bug publish the result eight clocks early.

## Receiver contract

The last data transfer fills a private output bank. A separate request called K asks the receiver to publish it. The producer holds K until acceptance or reset. The stream pin probe with `--replace 1` supports two policies.

- `--commit-mode immediate` accepts a valid K on an open slot.
- `--commit-mode observed` requires a previous unaccepted K from this generation. The first offer arms a one-bit register. The register stays set through blocked offers and clears on acceptance or reset.

Omitting the option keeps immediate acceptance and the original trace schema. Both explicit modes add three signals on every edge. `commit_slot` is the raw periodic opportunity. `commit_armed` is the register before the edge, always false in immediate mode. `commit_fire` marks actual acceptance. Reset wins even if both slot and armed are true. A reset row shows the old bit and the discarded bank's post-edge pending count of zero. The next clock must start disarmed. The slot calendar never restarts.

## Is one clock of observation expensive?

Use the [four-tile workload and masks](COMMIT_RISK.md). For an uninterrupted job first offering K at clock t, search for an open slot starting at t in immediate mode and at t + 1 in observed mode. Adding one to the **acceptance** time would give the wrong answer in both examples below.

- At launch 17 and shift 0 the first offer hits an open slot at clock 97. Observing the request first moves acceptance to 105.
- If the first slot is already closed, the receiver arms while waiting. The acceptance clock stays the same.

Across 12 write shifts and 24 launch phases, 41 pairs cost eight more clocks and 247 are unchanged. The table counts elapsed clocks. The replay numbers individual clocks from zero.

| Receiver | Write shift | Worst elapsed clocks | Over 101 clocks |
|---|---:|---:|---:|
| Immediate | +11 | 101 | 0 of 24 |
| Observed | +11 | 105 | 4 of 24 |
| Observed | +8 or +10 | 103 | 2 of 24 each |

No write shift restores the original guarantee. The projection reuses the data schedule because the receiver acts only after all writes. This argument would need revisiting if a new job could overlap publication.

## Fault injection and verification

From the project root with a C++17 compiler, Make, Python 3 and Node.js, run

```sh
make observed-check
python3 -B examples/commit_risk.py --commit-mode immediate
python3 -B examples/commit_risk.py --commit-mode observed
```

The Python calendar computes the first eligible edge from the data schedule. It checks permission against the preceding request in the same generation, then compares the trace, byte stores, array pins and final matrix. The tests also cover 180 seeded jobs, a 64-clock gap, an always-open receiver, invalid options and compatibility with older traces.

[The fault test](../tests/observed_fault.py) removes the reset clear only in a temporary build. It tries reset clocks 0 through 106 at launch 17 and shift 0. For resets 98–105 the first bad sample is always the next clock. The two runs agree on every store and the final matrix. At resets 98–103 even the acceptance time agrees. At resets 104 and 105 the faulty receiver accepts eight clocks early. The other 99 pairs match throughout. Reset 106 falls after normal completion. Run `python3 -B tests/observed_fault.py --write` after building the probe to regenerate the embedded samples. The default test compares them without writing.

The pin replay starts with no visible matrix. A [separate component test](../tests/commit_gate.cpp) starts with a published value and checks that it survives pending writes and cancellation across 4,608 combinations of policy, slot pattern and scheduled reset. This does not exercise a retained result through the full pin path. The replay controls are tested with a simulated DOM. The numbers describe synthetic C++ runs with one outstanding commit and a periodic receiver. No RTL timing, physical resource counts or device measurements are inferred.
