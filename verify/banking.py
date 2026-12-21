"""Turn matrix coordinates into per-bank queues, then transpose them into clocks."""
from collections import defaultdict
from itertools import zip_longest


def rounds(left, top, d, count, skew_a, skew_b):
    h, k, w = len(left), len(top), len(top[0])
    schedule = [defaultdict(list) for _ in range(k+h+w-2)]
    for side, matrix, skew in [(0,left,skew_a),(1,top,skew_b)]:
        for row, values in enumerate(matrix):
            for col, value in enumerate(values):
                lane = d+col if side else row
                address = row*len(values)+col
                word, byte = divmod(address,count)
                bank = (byte+skew*word)%count
                schedule[row+col][side,bank].append([lane,bank,address,value])
    for groups in schedule:
        queues = [sorted(q) for q in groups.values()]
        yield [sorted(item for item in row if item is not None)
               for row in zip_longest(*queues)] or [[]]
