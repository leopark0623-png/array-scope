"""Edge scoreboard, synthetic transactions and offline replay data."""
import json
import subprocess
from pathlib import Path

EXE = Path("build/pulse-port")
MAX = 2**31 - 1
IDLE = (0, 0, 0, 0, 0, 1)
STALL = (0, 0, 0, 0, 0, 0)
CANCEL = (0, 1, 1, 1, 1, 1)
RESET = (1, 1, 1, 1, 1, 1)


def request(start, count=1):
    return (0, 0, 1, start, count, 1)


class Calendar:
    """Compute a deadline once. Recover each partial prefix by direct modulo."""
    def __init__(self, p, phase, lanes, reuse):
        self.p, self.phase, self.lanes = p, phase, lanes
        self.mask = p in (2, 4, 8, 16, 32, 64)
        self.cache = reuse and not self.mask
        self.anchor = -1
        self.due = None

    def edge(self, t, x):
        reset, cancel, valid, start, count, ready = x
        live = not (reset or cancel)
        anchor = self.anchor
        bits = rem = grant = error = 0
        accept = int(live and self.due is None)
        present = int(live and self.due is not None and t >= self.due)
        if self.due is None:
            stage = 0
            if valid and accept:
                self.start = start
                self.end = start + (self.phase - start) % self.p + (count - 1) * self.p
                self.scan = t + 1 + int(self.mask or self.cache)
                # A cached answer must be the first eligible pulse or its predecessor.
                first = self.end - (count - 1) * self.p
                hit = anchor >= 0 and first in (anchor, anchor + self.p)
                self.reduce = not (self.mask or hit)
                self.due = self.scan + (32 // self.lanes if self.reduce else 0)
        elif t < self.scan:
            stage = 1
        else:
            stage = 2 if t < self.due else 3
            if self.reduce:
                bits = max(0, (self.due - t) * self.lanes)
                rem = (self.start >> bits) % self.p
            if present:
                error = int(self.end > MAX)
                grant = 0 if error else self.end
                if ready:
                    if self.cache and not error:
                        self.anchor = grant
                    self.due = None
        if not live:
            self.due = None
            if reset:
                self.anchor = -1
        return [stage, anchor, bits, rem, accept, present, error, grant]


def encode(seq):
    return " ".join(map(str, seq)) + "\n"


def replay(groups):
    payload = "".join(encode((*cfg, len(xs))) + "".join(map(encode, xs)) for cfg, xs in groups)
    rows = iter(subprocess.check_output([EXE], input=payload, text=True).splitlines())
    traces = []
    for cfg, xs in groups:
        ref = Calendar(*cfg)
        trace = []
        for t, x in enumerate(xs):
            expected = ref.edge(t, x)
            got = list(map(int, next(rows, "").split()))
            if expected != got:
                raise AssertionError((cfg, t, x, expected, got, xs[:t+1]))
            trace.append([*x, *got])
        traces.append(trace)
    if next(rows, None) is not None:
        raise AssertionError("extra edge")
    return traces


def stream(cfg, starts):
    """Hold each request until accepted, with no output stalls."""
    model = Calendar(*cfg)
    xs = []
    for start in starts:
        x = request(start)
        while True:
            y = model.edge(len(xs), x)
            xs.append(x)
            if y[4]:
                break
    while model.due is not None:
        model.edge(len(xs), IDLE)
        xs.append(IDLE)
    return xs


def dataset():
    cfg = (7, 2, 8, 1)
    warm = [request(9)] + [IDLE]*6
    jump = [request(30, 2)] + [IDLE]*5
    retry = [request(10)] + [IDLE]*3
    examples = [
        ("Cancel a blocked result", "Grant 37 waits for two clocks. Cancel wins over ready. "
         "Retrying at 10 still hits the committed 9 and returns 16.", cfg,
         warm + jump + [STALL, STALL, CANCEL] + retry),
        ("Accept the same result", "Accepting 37 replaces 9. The same retry at 10 now needs "
         "four reduction clocks to return 16.", cfg,
         warm + jump + [STALL, STALL, IDLE] + retry + [IDLE]*4),
        ("Reset during reduction", "Reset and cancel coincide. The next edge has no anchor. "
         "The interrupted request never reaches the output.", cfg,
         warm + jump[:4] + [RESET] + retry + [IDLE]*4),
        ("Overflow and recovery", "An out-of-range timestamp holds the error flag until ready. "
         "The previous grant survives the error.", cfg,
         warm + [request(MAX, 2)] + [IDLE]*5 + [STALL, IDLE] + retry),
        ("Power-of-two calendar", "A mask bypasses reduction. The next request waits through "
         "the first response. A mask never stores an anchor.", (8, 0, 4, 1),
         [request(0)] + [request(7, 2)]*3 + [IDLE]*3),
    ]
    traces = replay([(c, xs) for _, _, c, xs in examples])
    cases = [dict(title=a, note=b, cfg=list(c), rows=r)
             for (a, b, c, _), r in zip(examples, traces)]
    stats = []
    for step in (1, 100):
        for width in (1, 2, 4, 8):
            groups = []
            for reuse in (0, 1):
                c = (7, 2, width, reuse)
                groups.append((c, stream(c, range(0, 64*step, step))))
            answers = [[r[-1] for r in rows if r[11]] for rows in replay(groups)]
            if answers[0] != answers[1] or len(answers[0]) != 64:
                raise AssertionError("different transfers")
            stats.append([step, width, *(len(xs) for _, xs in groups)])
    return dict(cases=cases, stats=stats)


if __name__ == "__main__":
    print(json.dumps(dataset(), separators=(",", ":")))
