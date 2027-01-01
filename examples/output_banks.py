"""Three synthetic workloads for the output register banks."""
from packed_bytes import case, capture

LAYOUTS = (None,'linear','xor','stripe')


def job(cols, mask='1111111', policy='reread', layout=None):
    trial = dict(case(width=8 if cols==3 else 5),write=mask,commit='1',
                 ports=policy,pack_banks=layout)
    if cols in (1,2):
        a,b = [[2],[-3]],[[1,2][:cols]]
        trial.update(a=a,b=b,replacement=(a,b))
    elif cols!=3:
        raise ValueError('select 1, 2 or 3 columns')
    return trial


if __name__=='__main__':
    print('cols ready   policy   two_ports linear xor stripe (clocks through commit)')
    for n,bits in [(1,'1111111'),(2,'1111111'),(3,'101'),(3,'0000111')]:
        for policy in ('reread','reuse'):
            print(n,bits.ljust(7),policy.ljust(8),
                  *(len(capture(**job(n,bits,policy,m))['trace']) for m in LAYOUTS))
