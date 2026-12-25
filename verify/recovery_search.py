"""Exact bounded-gap service search for two tagged words and two resets.

Pure state transitions. No calls to the simulator, reference trace or bound.
"""
from typing import NamedTuple


class Request(NamedTuple):
    due: int
    issued: int
    owner: int
    word: int
    tag: int


class State(NamedTuple):
    sent: int = 0
    live: tuple = ()     # sorted in service order
    zeros: int = 0       # consecutive missing external grants
    release: int = 0     # optional feedback timer for word B
    held: int = -1       # reserved tag until acceptance or reset


class Scenario(NamedTuple):
    a: int
    b: int
    first: int
    second: int
    gap: int
    feedback: int = 0

    def validate(self):
        if (any(type(x) is not int for x in self) or
                not (1 <= self.a <= 5 and 1 <= self.b <= 5 and
                     1 <= self.first <= 4 and 1 <= self.second-self.first <= 4 and
                     1 <= self.gap <= 4 and 0 <= self.feedback <= 5)):
            raise ValueError('delays 1..5, first reset and spacing 1..4, gap 1..4, feedback 0..5')


def step(case, t, state, grant, read=True):
    sent, live, zeros, release, held = state
    zeros = 0 if grant else zeros + 1
    if zeros >= case.gap:
        raise ValueError('service gap exceeded')
    if t in (case.first, case.second):
        return State(0, live, zeros), ('X',)
    if sent == 2 and not live:
        # Before a reset the first job can get as far as activation.
        # There is no earlier result or spill in this domain.
        return State(sent, live, zeros), ('I',)

    owner = int(t > case.first) + int(t > case.second)
    offer = None
    if sent < 2 and len(live) < 2 and t >= release:
        if held == -1:
            held = int(any(r.tag == 0 for r in live))
        offer = Request(t + case[sent], t, owner, sent, held)
    send = bool(offer and read)
    if send:
        held = -1
        if sent == 0 and case.feedback:
            release = t + case.feedback
        sent += 1
    target = live[0] if live and live[0].due <= t else None
    take = bool(target and grant)
    pending = list(live[int(take):])
    if send:
        pending.append(offer)
    if take or sent != 1 or release <= t+1:
        release = 0

    edge = ('G', owner, 8*offer.word if offer else -1, offer.tag if offer else -1,
            int(send), target.tag if target else -1, int(take),
            target.owner if target else -1, 8*target.word if target else -1)
    return State(sent, tuple(sorted(pending)), zeros, release, held), edge


def finishes(case, greedy=False):
    """Map each possible publication clock to one low-denial service prefix."""
    case.validate()
    front = {State(): ''}
    done = {}
    # After the second reset, at most four replies, two issues and
    # one feedback timeout remain. Charge each service in isolation.
    limit = case.second + 2 + case.feedback + 4*(max(case.a, case.b)+case.gap)
    for t in range(limit+1):
        following = {}
        for s, prefix in front.items():
            can_wait = s.zeros+1 < case.gap
            due = s.live and s.live[0].due <= t and t not in (case.first, case.second)
            choices = (int(not (due and can_wait)),) if greedy else ((1, 0) if can_wait else (1,))
            for bit in choices:
                nxt, _ = step(case, t, s, bit)
                if t > case.second and nxt.sent == 2 and not nxt.live:
                    # I A B T M C V, all downstream ports ready.
                    table, key = done, t+7
                else:
                    table, key = following, nxt
                path = prefix + str(bit)
                if key not in table or (path.count('1'), path) > (table[key].count('1'), table[key]):
                    table[key] = path
        front = following
        if not front:
            return done
    raise RuntimeError('search did not drain')
