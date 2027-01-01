"""Run the same guarded collector with two different arbitration policies."""
from guarded import chain, shared, capture


def compare(case=chain, mask='10110', phase=6):
    job = dict(case(mask, phase), pack_ahead='guarded')
    return [(j, capture(**j)) for j in (dict(job, bus=b) for b in ('priority', 'fair'))]


def decisions(job, run):
    for e in run['trace']:
        t = e['cycle']
        inp = e.get('input', e)
        read = inp['panel'] in ('A', 'B') and job['read'][t % len(job['read'])] == '1'
        write = e['panel'] == 'C' and job['write'][t % len(job['write'])] == '1'
        if read and write:
            yield t, 'input' if inp['ready'] else 'output', inp['target'], inp['offset'], e['offset']


if __name__ == '__main__':
    for job, run in compare():
        print(job['bus'], len(run['trace']), 'clocks through commit')
        print('clock winner input_tile input_offset output_offset')
        for event in decisions(job, run):
            print(*event)
