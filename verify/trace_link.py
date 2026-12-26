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
        if t in cfg.resets and not cfg.keep_head:
            discarded += len(partial)
            partial.clear()
        expected = [-1, 0, 0, 0]
        if row[6] >= 0:
            if (t in cfg.resets and not cfg.keep_head) or row[6] != len(received) or len(received) >= len(words):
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
    if cfg.keep_head:
        check_stream(beats, cfg.ready, width, words)
    return discarded, held


def check_stream(beats, ready, width, words):
    """Check an irreversible receiver without seeing resets or reader state."""
    if (type(width) is not int or width not in (8, 16, 32)
            or not isinstance(ready, str) or not ready or '1' not in ready or set(ready)-set('01')):
        raise ValueError('invalid stream configuration')
    source = b''.join(word.to_bytes(4, 'little') for word in words)
    pos = 0
    size = width // 8
    stalled = False
    for t, beat in enumerate(beats):
        if not isinstance(beat, list) or len(beat) != 4 or any(type(v) is not int for v in beat):
            raise ValueError(f'clock {t} invalid beat')
        if beat == [-1, 0, 0, 0]:
            if stalled or pos % 4:
                raise ValueError(f'clock {t} withdrew an offer at byte {pos}')
            continue
        if pos >= len(source):
            raise ValueError(f'clock {t} extra transfer')
        take = int(ready[t % len(ready)])
        want = [pos % 4 // size, int.from_bytes(source[pos:pos+size], 'little'),
                int((pos+size) % 4 == 0), take]
        if beat != want:
            raise ValueError(f'clock {t} incorrect offer at byte {pos}')
        pos += size * take
        stalled = not take
    if pos != len(source):
        raise ValueError(f'incomplete stream at byte {pos}')
    return pos
