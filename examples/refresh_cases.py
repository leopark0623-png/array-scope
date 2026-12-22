"""Fixed 32-term schedules with stable, changing and rapidly changing service times."""
from itertools import product


def fresh():
    masks = ('1','10','001','1100','00000001','1000000000000001')
    patterns = ((),(26,),(22,37,54),(24,28,32,36,40,44,48,52,56))
    for pair,mask,edges,rotate in product(((1,6),(6,1),(2,4),(4,2)),masks,patterns,(False,True)):
        table = tuple(pair[(t+sum(t>=edge for edge in edges))%2] for t in range(64))
        yield (32,table,mask,0,3,1,rotate),pair,edges


def validation():
    """A separate grid for the one-wait budget after seeing the first sweep."""
    for pair,mask,edges,rotate in product(((1,7),(7,1),(3,6),(6,3)),
                                         ('01','101','10001','1110','000001'),
                                         ((),(33,),(23,31,49,58)),(False,True)):
        table = tuple(pair[(t+sum(t>=edge for edge in edges))%2] for t in range(64))
        yield (32,table,mask,0,4,2,rotate),pair,edges
