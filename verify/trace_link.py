"""Reassemble the trace using only the sink interface and its reset contract."""


def reassemble(job, cfg, words):
    width = cfg.sink_bits
    if (type(width) is not int or width not in (8, 16, 32)
            or type(job.get('sink_bits')) is not int or job['sink_bits'] != width):
        raise ValueError('wrong sink width')
    size = width // 8
    beats = job.get('beats')
    if not isinstance(beats, list) or len(beats) != len(job['coupled']):
        raise ValueError('wrong beat count')
    partial = bytearray()
    received = []
    discarded = held = 0
    for t, (row, beat) in enumerate(zip(job['coupled'], beats, strict=True)):
        if not isinstance(beat, list) or len(beat) != 4 or any(type(v) is not int for v in beat):
            raise ValueError(f'clock {t} invalid beat')
        if t in cfg.resets:
            discarded += len(partial)
            partial.clear()
        expected = [-1, 0, 0, 0]
        if row[6] >= 0:
            if t in cfg.resets or row[6] != len(received) or len(received) >= len(words):
                raise ValueError(f'clock {t} wrong beat owner')
            start = len(partial)
            chunk = words[len(received)].to_bytes(4, 'little')[start:start+size]
            fire = int(cfg.ready[t % len(cfg.ready)])
            expected = [start // size, int.from_bytes(chunk, 'little'), int(start+size == 4), fire]
        elif partial:
            raise ValueError(f'clock {t} interrupted word')
        if beat != expected:
            raise ValueError(f'clock {t} expected beat {expected} got {beat}')
        if beat[3]:
            partial.extend(beat[1].to_bytes(size, 'little'))
            if beat[2]:
                received.append(int.from_bytes(partial, 'little'))
                partial.clear()
        elif beat[0] >= 0:
            held += 1
        if row[8] != len(received):
            raise ValueError(f'clock {t} early or late release')
    if partial or received != words:
        raise ValueError('incomplete byte stream')
    return discarded, held
