"""A three-by-three result on four physical processing elements."""
from stream_pins import capture


def case(pattern='distinct', width=7, bus='parallel', reset=0):
    # The last (zero) product consumes a token with the adder disabled.
    scale,first = {'zeros':([0,0,0],[5,-3,9]),
                   'equal':([1,1,1],[5,5,5]),
                   'distinct':([1,2,3],[5,-3,9])}[pattern]
    a = [[x,0,0] for x in scale]
    b = [first,[0,1,0],[2,0,-1]]
    return dict(a=a,b=b,size=2,order='snake',cache=2,width=width,space=16,
                read='101',write='00001',commit='001',holds=1,reset=reset,
                bus=bus,replacement=(a,b))


if __name__=='__main__':
    run = capture(**case())
    print('pack_clock offset generation tile pe final_token_clock lane')
    for row in run['routes']:
        print(*row)
    print('C',run['c'])
