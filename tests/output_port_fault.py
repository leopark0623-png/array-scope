"""Erase the reader's protected slot on a mask gap in a temporary build."""
from tempfile import TemporaryDirectory

from test_output_port import check_port, verify
from observed_fault import compile_fault
from output_port import trial, capture, timing
from store_forecast import replay, witness


def expire(src):
    path = src/'sink.hpp'
    text = path.read_text()
    site = 'if (eligible && cfg.output_port==Config::OutputPort::Fair) reader_owed = stored;'
    if text.count(site)!=1:
        raise AssertionError('protection update changed')
    path.write_text(text.replace(site,
        'if (cfg.output_port==Config::OutputPort::Fair) reader_owed = eligible && stored;'))


if __name__=='__main__':
    with TemporaryDirectory() as tmp:
        exe = compile_fault(tmp,expire)
        # Back-to-back collisions alone cannot expose expiration.
        control = trial('fair',3,64,'000110')
        if check_port(control)!=capture(**control,exe=exe):
            raise AssertionError('unexpected change without a gap')
        cfg = trial('fair',2,55,'010001')
        good = check_port(cfg)
        bad = capture(**cfg,exe=exe)
        first = next(i for i,(a,b) in enumerate(zip(good['trace'],bad['trace'])) if a!=b)
        if (first!=59 or good['c']!=bad['c'] or timing(good)[-1]!=82 or timing(bad)[-1]!=90
                or bad['reader']['conflicts']!=[[55,1],[59,1]]):
            raise AssertionError('unexpected fault signature')
        try:
            verify(cfg,bad)
        except AssertionError as error:
            if str(error)!='output arbitration':
                raise
        else:
            raise AssertionError('lost protection escaped the reference check')
        print('Fault detected at the second collision, clock 59. Same product, finish 82 -> 90.')

        # An early write still satisfies the numeric upper bound.
        for gap in (4,32):
            cfg = witness(gap)
            ref = check_port(cfg)
            bad = capture(**cfg,exe=exe)
            t = cfg['reader_start']
            expected = t+3*gap
            early = t+gap
            if bad['c'] != ref['c'] or bad['snapshots'][2][2] != ref['snapshots'][2][2]:
                raise AssertionError('unexpected product change')
            if not bad['trace'][early]['ready'] or bad['trace'][early]['panel']!='C':
                raise AssertionError('missing early grant')
            try:
                replay(cfg,bad)
            except AssertionError as error:
                if str(error)!=f'clock {early} expected grant at {expected}':
                    raise
            else:
                raise AssertionError('early grant escaped forecast')
            print(f'Gap {gap} caught early grant at {early}, predicted {expected}')
