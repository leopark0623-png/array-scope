"""Cross-check event deadlines and serial launch against independent calendars."""
import subprocess
import unittest

from pin_reference import calendar, OutputCalendar
from slot_rom import holdout, EXE, BASE, compare, fixture, mask, messages, pack, replay, summary
from test_output_port import check_port
from commit_sweep import fixtures
from slot_replay import check_page


def absolute_events(job, slots, start):
    # No producer transfers before start. The reader has not requested
    # anything yet. Keep the absolute origin of every periodic mask.
    cfg = dict(job,commit=mask(slots))
    first = calendar(dict(cfg,replacement=(job['a'],job['b'])),start)
    cfg = dict(cfg,read=job.get("later",job["read"]))
    service = OutputCalendar(cfg,first)
    p = first[3][-1]['cycle']
    middle = calendar(dict(cfg,replacement=job['update']),p+1,service)
    q = middle[3][-1]['cycle']
    if service.release()>=q or job['reader_start']<p:
        raise AssertionError('unexpected reader interval')
    last = calendar(dict(cfg,read=job.get('last_read',cfg['read'])),q+1)
    events = []
    for seg in (first,middle,last):
        edges = seg[3]
        events.append(next(x['cycle'] for x in edges if x['panel'] in ('A','B') and x['ready']))
        events.append(max(x['cycle'] for x in edges if x['panel']=='C' and x['ready']))
    return (p,q,last[3][-1]['cycle'],service.release(),0,*events)


class BytePort(unittest.TestCase):
    def test_decision_boundary(self):
        k = (1,1,0)
        jobs = {k:dict(next(fixtures())[1],read='01')}
        table = {(1,1):(3,11,19,27)}
        for latency,expected,late in [(6,35,False),(7,35,False),(8,34,True)]:
            rows,meta = replay(jobs,table,latency)
            self.assertEqual(meta[k],(-1 if late else latency*4,28,late,3 if late else 4))
            self.assertEqual(rows[k][0],expected)
            selected = BASE if late else table[k[:2]]
            self.assertEqual(rows[k],absolute_events(jobs[k],selected,0))

    def test_invalid_requests(self):
        job = next(fixtures())[1]
        valid = pack([mask(BASE)])
        for image,key,delay,mode in [(valid,1,1,0),(valid,0,0,1),(valid,0,65,2),
                                     (valid,0,1,3),(valid[:-1],0,1,0),
                                     (bytes([1,0,0,0,0]),0,1,0),
                                     (bytes([1,255,255,255,255]),0,1,1),
                                     (bytes([3]+[4]*12+[3]),0,1,1)]:
            result = subprocess.run([EXE,'--edges'],text=True,capture_output=True,
                                    input=messages(image,1,[(job,key,delay,mode)]))
            self.assertEqual(result.returncode,1)
            self.assertFalse(result.stdout)


class Timing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.jobs,cls.base,cls.profiles,cls.table = fixture()
        cls.results = compare(cls.jobs,cls.base,cls.profiles,cls.table)

    def test_page(self):
        check_page(self.base,self.results)

    def test_serial_calendar(self):
        rows,meta = self.results['serial']
        for k,j in self.jobs.items():
            self.assertEqual(rows[k],absolute_events(j,self.table[k[:2]],meta[k][0]),k)

    def test_latency_cost(self):
        expected = {'serial':(12143,-7,128,1089,814,337),
                    'parallel':(-4017,-7,0,1213,1027,0),
                    'shared':(-4017,-7,0,1213,1027,0),
                    'slow':(-3096,-7,0,884,1356,0)}
        for name,(rows,meta) in self.results.items():
            self.assertEqual(next(summary((self.base,rows))),expected[name])
            self.assertEqual(sum(x[2] for x in meta.values()),{'shared':4,'slow':646}.get(name,0))
        k = (31,3,0)
        self.assertEqual(self.results['serial'][0][k][5::2],(65,747,2607))
        self.assertEqual(self.results['shared'][0][k][5::2],(3,685,2483))
        self.assertEqual(self.results['shared'][0],self.results['parallel'][0])

    def test_successor_drift(self):
        for shift,worst,slower in [(1,16,24),(-1,6,20)]:
            changed,ref,actual,meta = holdout(self.jobs,self.table,shift)
            self.assertEqual(len(changed),312)
            diff = next(summary((ref,actual)))
            self.assertEqual((diff[2],diff[-1]),(worst,slower))
            for k,j in changed.items():
                self.assertEqual(ref[k],absolute_events(j,BASE,0))
                selected = BASE if meta[k][2] else self.table[k[:2]]
                self.assertEqual(actual[k],absolute_events(j,selected,0))
            if shift==1:
                key = (6,6,1)
                self.assertEqual(ref[key][:3],(146,506,610))
                self.assertEqual(actual[key][:3],(146,513,626))

    def test_full_trace_reference(self):
        for k in [(1,0,0),(1,1,1),(2,1,0),(7,0,1),(31,3,0),(64,63,1)]:
            for rows,meta in self.results.values():
                elapsed,_,late,_ = meta[k]
                slots = BASE if late else self.table[k[:2]]
                shift = elapsed if rows is self.results['serial'][0] else 0
                cfg = dict(self.jobs[k],commit=mask(slots))
                for port in ('read','write','reader_ready','commit'):
                    bits = cfg[port]
                    i = shift%len(bits)
                    cfg[port] = bits[i:]+bits[:i]
                cfg['reader_start'] -= shift
                r = check_port(cfg)
                self.assertEqual(rows[k][:3],tuple(s[0]+shift for s in r['snapshots'][1:]))
                self.assertEqual(rows[k][3],r['reader']['beats'][-1][0]+shift)
