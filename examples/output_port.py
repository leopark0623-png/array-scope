"""One output service slot shared by writes and a pinned result reader."""
from producer_banks import capture, metrics, sequence

POLICIES = (None, 'write', 'fair')


def trial(port, banks=2, start=48, mask='0001', width=1):
    return dict(sequence(banks,width,mask,start),output_port=port)


def timing(run):
    m = metrics(run)
    return [m['release'],run['snapshots'][2][0],m['launch'],m['commit'],
            max(m['commit'],m['release'])]


if __name__=='__main__':
    print('policy, [reader end, second publication, third launch, final publication, both done], conflicts')
    for port in POLICIES:
        r = capture(**trial(port))
        print(port or 'dedicated',timing(r),r['reader'].get('conflicts',[]))
