"""Separate evaluation grid for range expiration and periodic probing."""
from itertools import product


def changes():
    for pair,mask,flip,rotate in product(((1,5),(5,1)),('01','101','1001'),(0,27,39,51),(False,True)):
        table = tuple(pair[(t+int(bool(flip) and t>=flip))%2] for t in range(64))
        yield (32,table,mask,0,3,1,rotate),'-'.join(map(str,pair)),flip
