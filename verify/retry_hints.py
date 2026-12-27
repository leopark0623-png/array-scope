"""Decode optional reset observations without inspecting the full port trace."""
from verify.visibility import Watch

# Codeword index = (direct << 1) | peer_retired. Zero gives no speedup.
CODES = {3: (0b000, 0b011, 0b101, 0b110),
         5: (0b00000, 0b10011, 0b11100, 0b01111)}


def encode(flags, width=5):
    if type(flags) is not int or not 0 <= flags <= 3:
        raise ValueError('invalid retry flags')
    if type(width) is not int or width not in CODES:
        raise ValueError('expected width 3 or 5')
    return CODES[width][flags]


class HintWatch(Watch):
    """One aligned symbol on each reset. Ignore absent or invalid hints."""
    def __init__(self, cfg, width=5):
        super().__init__(cfg)
        encode(0, width)
        self.width = width
        self.retired = False
        self.fallbacks = 0
        self.flags = 0

    def step(self, edge, reset, beat, symbol=None):
        if not reset and symbol is not None:
            raise ValueError('misaligned reset observation')
        if reset:
            codes = CODES[self.width]
            flags = codes.index(symbol) if type(symbol) is int and symbol in codes else None
            # The peer cannot restart in this model. Discard the whole
            # observation if it contradicts an earlier completion.
            if flags is None or (self.retired and not flags & 1):
                self.fallbacks += 1
                self.flags = 0
            else:
                self.flags = flags
                self.retired = bool(flags & 1)
        return super().step(edge, reset, beat)

    def limit(self, reset):
        return super().limit(reset, direct=bool(self.flags & 2), retired=bool(self.flags & 1))
