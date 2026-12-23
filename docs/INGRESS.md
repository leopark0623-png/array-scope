# Can we trust the event log?

On clock 41 the memory model offers a response with READY low. Delete that first
`hold` from the decoded log. Clock 42 now looks like the first offer and clock
43 still transfers the correct bytes. An event-only stability check accepts
this history. The C++ port sample still has VALID high at 41, so comparing
the two records identifies the missing offer at its original clock.

![In 26 omissions and 26 reversed labels, event stability caught 7 and 19. Raw comparison caught 26 in each group.](../examples/ingress.svg)

The [study](../examples/ingress_study.py) edits one of 26 response events in
a single 46-clock synthetic run. Each event is first omitted and then, in a
separate trial, given the opposite READY label within the same class. All
clock delimiters and raw samples stay intact. The [event monitor](HOLDS.md)
detects 26 of 52 edits. The [port comparison](../verify/ingress.py) detects
52 of 52 at the edited edge. Neither score uses the full schedule predictor.
These counts measure sensitivity to these edits only.

## Reproduce from the project directory

Use C++17, Make and Python 3.10 or later. The witness supplies only the
stimulus here. The normal receiver runs without the byte injection.

```sh
make build/watch
python3 -c 'import json; print(json.load(open("examples/hold_pulse.json"))["stimulus"].strip())' > build/input.txt
build/watch --ingress < build/input.txt > build/decoded.txt 2> build/port.csv
python3 -B -m verify.ingress examples/hold_pulse.json build/port.csv build/decoded.txt
python3 -B examples/ingress_study.py --check
python3 -B -m unittest discover -s tests -p test_ingress.py
python3 -B examples/ingress_sweep.py
```

The first check prints `46 response edges agree`. Compare the [clean CSV](../examples/ingress.csv)
and [decoded log](../examples/ingress.events). On a successful invocation,
`--ingress` adds a CSV header per input case on stderr. The original stdout
format stays intact. The CLI checks one complete shaped case at a time and
also runs the Python schedule and product reference.

## What happens on rejection?

The [C++ tap](../src/stream.hpp) observes the selected reply before the
receiver classifies it. [The writer](../tests/watch.cpp) records each
edge, reset, VALID, READY, tag, slot, sequence, four-bit mask and four signed
bytes. Bit zero selects d0. Inactive bytes and idle IDs are zero-filled.
Reset forces VALID low and preserves the scheduled READY bit for inspection.
A pending response must return unchanged on the next non-reset edge, even
when cancellation changes its destination. Copies can outlive publication.

The study builds a temporary sender with a byte fault and keeps the receiver
guards enabled. On exit status 2 it separates the final diagnostic from the
CSV and checks it against the independently found violation. It checks the
decoded prefix against the Python calendar, including any link activity
before the rejected offer. No success record is appended.

| Injection | First hold | Rejection | READY | Lane 0 expected → observed |
| --- | ---: | ---: | ---: | ---: |
| Middle of a stall | 41 | 42 | 0 | −15 → −16 |
| Transfer edge | 41 | 42 | 1 | −15 → −16 |
| Following reset at 18 | 17 | 19 | 1 | −16 → −15 |

The [rejected CSV](../examples/ingress_rejected.csv) ends at 42. Its
[decoded prefix](../examples/ingress_rejected.events) ends at 41. Treating
this pair as a complete transaction is a test failure. The [regressions](../tests/test_ingress.py)
also delete each raw row and flip each READY bit separately, including idle
and reset clocks.

## Scope

Across 5,296 completed [shape and link cases](../examples/origin_sweep.py),
1,502,882 clocks matched the decoded stream and independent Python reference.
This includes 921,058 non-reset idle edges and 483 post-publication edges.
These categories can overlap. Another 284 cases lacked a scheduling guarantee
and are excluded from the edge totals.

Both channels share the C++ sender. A consistently incorrect byte can satisfy
stability and appear in both logs. Keep the independent operand and schedule
checks enabled. The CSV models two-state signals and rejects unknown tokens.
It cannot establish electrical timing, RTL equivalence or hardware performance.

[Back to ArrayScope](../README.md)
