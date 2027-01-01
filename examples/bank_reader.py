"""One reader, two physical output banks and a producer that may reset."""
from retained_pins import job, capture


def request(cut=67,start=64,width=1,ready='1'):
    return dict(job(cut),reader_start=start,reader_width=width,reader_ready=ready)


def summarize(run):
    beats = run['reader']['beats']
    end = run['transaction']['commit_cycle']
    return dict(first=beats[0][0],last=beats[-1][0],publication=end,
                tail=max(0,beats[-1][0]-end),
                held_byte_clocks=sum(b[5] for b in beats),
                words=[x for b in beats if b[4] for x in b[6]])


if __name__=='__main__':
    for args in [(67,64,1,'1'),(67,64,2,'1'),(67,64,2,'0010'),
                 (66,80,1,'1'),(67,66,2,'1')]:
        print(args,summarize(capture(**request(*args))))
