"""A sticky reader priority bit breaks the bound without changing the product."""
from tempfile import TemporaryDirectory
from test_output_port import check_port
from observed_fault import compile_fault
from store_bound import audit, witness, capture


def sticky(src):
    p = src/'sink.hpp'
    s = p.read_text()
    line = 'reader_owed = stored;'
    if s.count(line)!=1:
        raise AssertionError('reader state update moved')
    p.write_text(s.replace(line,'reader_owed = stored || reader_owed;'))


if __name__=='__main__':
    with TemporaryDirectory() as tmp:
        exe = compile_fault(tmp,sticky)
        for gap in (1,4,32):
            cfg = witness(gap)
            ref = check_port(cfg)
            bad = capture(**cfg,exe=exe)
            t = cfg['reader_start']
            deadline = t+3*gap
            if bad['c']!=ref['c'] or bad['snapshots'][2][2]!=ref['snapshots'][2][2]:
                raise AssertionError('unexpected numerical failure')
            if any(e['ready'] or e['panel']!='C' for e in bad['trace'][t+1:deadline+1]):
                raise AssertionError('expected three lost write slots')
            try:
                audit(cfg,bad)
            except AssertionError as err:
                if not str(err).startswith(f'clock {deadline} grant mismatch'):
                    raise
            else:
                raise AssertionError('sticky priority escaped the monitor')
            print('gap',gap,'first erroneous grant at',deadline)
