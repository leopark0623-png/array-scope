"""Schedule ArrayScope's resumable port with periodic read and write readiness."""
import argparse
import json
from math import lcm


class Calendar:
    """Rank and select ready edges on a repeating binary calendar."""

    def __init__(self, mask):
        if (type(mask) is not str or not 1 <= len(mask) <= 64 or
                set(mask) - {'0', '1'} or '1' not in mask):
            raise ValueError('ready masks require 1 to 64 bits with at least one 1')
        self.period = len(mask)
        self.edges = [i for i, bit in enumerate(mask) if bit == '1']
        self.prefix = [mask[:i].count('1') for i in range(len(mask))]

    def before(self, t):
        periods, phase = divmod(t, self.period)
        return periods*len(self.edges) + self.prefix[phase]

    def finish(self, t, beats):
        if not beats:
            return t
        periods, index = divmod(self.before(t)+beats-1, len(self.edges))
        return periods*self.period + self.edges[index] + 1


class Scheduler:
    """A frontier entry ends just before the selected tile's first compute edge."""

    def __init__(self, m, k, n, *, size=4, cache=2, bandwidth=8, stage=0,
                 stalls=0, read_ready='1', write_ready='1'):
        for name, value, lo, hi in [
            ('m',m,1,128), ('k',k,1,128), ('n',n,1,128), ('size',size,1,16),
            ('cache',cache,2,128), ('bandwidth',bandwidth,1,65536),
            ('stage',stage,0,4096), ('stalls',stalls,0,1)
        ]:
            if type(value) is not int or not lo <= value <= hi:
                raise ValueError(f'{name} must be an integer in [{lo}, {hi}]')
        self.read = Calendar(read_ready)
        self.write = Calendar(write_ready)
        self.period = lcm(self.read.period, self.write.period)
        self.width, self.space, self.capacity = bandwidth, stage, cache
        self.cols = (n+size-1)//size
        self.count = self.cols*((m+size-1)//size)
        if self.count > 128:
            raise ValueError('phase scheduling supports up to 128 tiles')
        self.pairs, self.volumes, self.windows, self.stores = [], {}, [], []
        for tile in range(self.count):
            i, j = divmod(tile, self.cols)
            h, w = min(m-i*size,size), min(n-j*size,size)
            a, b = i, -1-j
            self.pairs.append((a,b))
            self.volumes[a], self.volumes[b] = h*k, w*k
            work = k+h+w-2
            self.windows.append(work + stalls*((work+2)//5))
            self.stores.append(self.beats(4*h*w))

    def beats(self, amount):
        return (amount+self.width-1)//self.width

    def advance(self, t, tags, tile):
        """Return next compute clock, oldest-first LRU and new input bytes."""
        a, b = self.pairs[tile]
        x = 0 if a in tags else self.volumes[a]
        y = 0 if b in tags else self.volumes[b]
        reads = self.beats(x)+self.beats(y)
        updated = tuple(v for v in tags if v != a and v != b) + (a,b)
        if tags:
            current = tags[-2]*self.cols - 1 - tags[-1]
            end = t+self.windows[current]
            # Only full beats may enter the stage. A short panel tail consumes
            # its actual bytes. If A does not fit, B cannot bypass it.
            if self.space < x:
                fit = self.space//self.width
            elif self.space < x+y:
                fit = self.beats(x)+(self.space-x)//self.width
            else:
                fit = reads
            # The last issue can be blocked and drain past the window.
            issues = 1 + self.read.before(end-1)-self.read.before(t)
            early = min(fit, issues)
            store_at = max(end, self.read.finish(t,early))
            t = self.write.finish(store_at,self.stores[current])
            reads -= early
        return self.read.finish(t,reads), updated[-self.capacity:], x+y

    def finish(self, t, last):
        return self.write.finish(t+self.windows[last], self.stores[last])

    def prefix(self, path):
        t, tags, traffic = 0, (), 0
        for tile in path:
            t, tags, amount = self.advance(t,tags,tile)
            traffic += amount
        return t, tags, traffic

    def score(self, path):
        path = tuple(path)
        if sorted(path) != list(range(self.count)) or any(type(x) is not int for x in path):
            raise ValueError('expected a permutation of tile IDs')
        t, _, traffic = self.prefix(path)
        return self.finish(t,path[-1]), traffic, path

    def solve(self, beam=0):
        if type(beam) is not int or not 0 <= beam <= 64:
            raise ValueError('beam must be 0 (exact) or 1 to 64')
        if not beam and self.count > 8:
            raise ValueError('exact search stops at eight tiles, use --beam 1 through 64')
        row = tuple(range(self.count))
        fixed = dict(row=self.score(row),
                     col=self.score(sorted(row,key=lambda i:i%self.cols)),
                     snake=self.score(sorted(row,key=lambda i:
                                             (i//self.cols,-i if i//self.cols%2 else i))))
        # Bound tracks the ideal work still owed, including the current tile.
        ideal = [w+s for w,s in zip(self.windows,self.stores)]
        frontier = {((1<<self.count)-1,(),0):(0,0,(),sum(ideal))}
        expanded = transitions = pruned = merged = 0
        peak = 1
        for _ in row:
            layer = {}
            expanded += len(frontier)
            for (mask,tags,_phase),(t,traffic,path,bound) in frontier.items():
                due = bound - (ideal[path[-1]] if path else 0)
                todo = mask
                while todo:
                    bit = todo & -todo
                    todo ^= bit
                    tile = bit.bit_length()-1
                    clock, cache, amount = self.advance(t,tags,tile)
                    key = mask ^ bit, cache, clock % self.period
                    candidate = clock, traffic+amount, path+(tile,), due
                    transitions += 1
                    if key in layer:
                        merged += 1
                        if layer[key] <= candidate:
                            continue
                    layer[key] = candidate
            peak = max(peak,len(layer))
            if beam and len(layer) > beam:
                def rank(item):
                    t, traffic, path, due = item[1]
                    return (t+due if item[0][0] else self.finish(t,path[-1]),traffic,path)
                pruned += len(layer)-beam
                layer = dict(sorted(layer.items(),key=rank)[:beam])
            frontier = layer
        search = min((self.finish(t,path[-1]),traffic,path)
                     for t,traffic,path,_ in frontier.values())
        best = min(search,*fixed.values())
        if not beam and best != search:
            raise RuntimeError('exact search lost a baseline')

        def pack(score):
            return dict(cycles=score[0], read_bytes=score[1], path=list(score[2]))
        return dict(period=self.period, beam=beam, exact=not pruned, expanded=expanded,
                    transitions=transitions, merged=merged, peak_layer=peak,
                    pruned=pruned, search=pack(search), selected=pack(best),
                    **{name:pack(score) for name,score in fixed.items()})


def main():
    parser = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    for dim in 'mkn':
        parser.add_argument(dim, type=int)
    for name, default in dict(size=4,cache=2,bandwidth=8,stage=0,stalls=0,beam=0).items():
        parser.add_argument('--'+name,type=int,default=default)
    parser.add_argument('--read-ready',default='1')
    parser.add_argument('--write-ready',default='1')
    args = vars(parser.parse_args())
    beam = args.pop('beam')
    try:
        result = Scheduler(**args).solve(beam)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result,indent=2))


if __name__ == '__main__':
    main()
