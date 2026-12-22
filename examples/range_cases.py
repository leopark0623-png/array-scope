"""Additional workloads for the interval controller."""
from itertools import product


def extra():
    for flight,mask,cut,rotate in product(
            ((2,), (7,), (1,3), (5,2), (3,1,4), (2,6,1,5,3,7,4)),
            ('1110','00101','1000001','010011'), (0,7,11), (False,True)):
        yield 8,flight,mask,cut,5,1,rotate
