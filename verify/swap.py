"""Predict a single byte swap from the workload alone, without a bus trace."""
from itertools import combinations
from .edges import require


def tiles(job, d):
    a, b = job
    require(type(d) is int and 1 <= d <= 16, 'invalid array size')
    require(a and b and b[0] and all(len(r)==len(b) for r in a)
            and all(len(r)==len(b[0]) for r in b), 'invalid matrix dimensions')
    for row in range(0,len(a),d):
        columns = list(range(0,len(b[0]),d))
        if (row//d)%2:
            columns.reverse()
        for col in columns:
            yield row, col, min(d,len(a)-row), min(d,len(b[0])-col)


def sites(job, d):
    """Each pair of lanes at offsets u,v overlaps for max(0,K-|u-v|) steps."""
    k = len(job[1])
    for tile,(_,_,h,w) in enumerate(tiles(job,d)):
        for x,y in combinations([*range(h),*range(d,d+w)],2):
            for step in range(max(x%d,y%d), k+min(x%d,y%d)):
                yield tile,step,x,y


def predict(job, d, site):
    """Return the two original bytes and sparse changes to global outputs."""
    a,b = job
    grid = list(tiles(job,d))
    require(isinstance(site,(list,tuple)) and len(site)==4 and
            all(type(i) is int for i in site),'invalid site')
    tile,step,x,y = site
    require(0 <= tile < len(grid) and 0 <= x < y < 2*d,'invalid tile or pair')
    row,col,h,w = grid[tile]
    # Rebuild only this tile. Other uses of the same cached rows are unaffected.
    left = [list(r) for r in a[row:row+h]]
    top = [list(r[col:col+w]) for r in b]

    def address(lane):
        pos = lane%d
        q = step-pos
        require(pos < (h if lane<d else w) and 0 <= q < len(b),'inactive lane')
        return (left[pos],q) if lane<d else (top[q],pos)

    u,i = address(x)
    v,j = address(y)
    before = u[i],v[j]
    u[i],v[j] = before[::-1]
    delta = {}
    for r in range(h):
        for c in range(w):
            diff = sum(left[r][q]*top[q][c] - a[row+r][q]*b[q][col+c]
                       for q in range(len(b)))
            if diff:
                delta[row+r,col+c] = diff
    return before,delta
