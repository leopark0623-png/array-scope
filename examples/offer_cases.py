"""A separate fixed grid for evaluating response timing estimators."""
from itertools import product


def holdout():
    flights = ((1,), (3,), (2,5), (6,2), (1,5,3), (5,1,2,6,3))
    masks = ('101', '0110', '10001', '0001')
    for f,m,z,(g,b),r in product(flights,masks,(0,9,12),((3,0),(6,1)),(False,True)):
        yield 8,f,m,z,g,b,r
