"""Build a dependency-free SVG from the actual panel misses in two traces."""


def render(runs):
    selected = [next(r for r in runs if r['m'] == 5 and r['order'] == kind)
                for kind in ['snake', 'optimal']]
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 556" width="1080" height="556" role="img" aria-labelledby="title desc">',
           '<title id="title">Seven cache misses, two different costs</title>',
           '<desc id="desc">The same matrix multiplication, with each input read drawn to scale. '
           'Edge panels are smaller, so reloading them costs fewer cycles.</desc>']

    def rect(x, y, w, h, fill, radius=0):
        svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}" rx="{radius}"/>')

    def label(x, y, string, size=18, color='#e8f0f6', weight=400, end='start'):
        svg.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" '
                   f'font-weight="{weight}" text-anchor="{end}">{string}</text>')

    rect(0, 0, 1080, 556, '#0b131e', 22)
    svg.append('<g font-family="DejaVu Sans, sans-serif">')
    label(42, 49, 'ARRAYSCOPE    /    MEMORY TRAFFIC', 17, '#6de3ec', 700)
    label(1038, 49, 'SYNTHETIC   ·   INT8', 16, '#acc1d1', 400, 'end')
    label(40, 104, 'Seven misses. Two different costs.', 40, '#eff6fb', 700)
    label(42, 145, '5 × 7 by 7 × 10   /   4 × 4 array   /   2 panel slots   /   8 bytes per cycle', 21, '#b1c4d3')
    for x, name, color in [(42, 'A panel', '#68e1e9'), (177, 'B panel', '#c1a8ff')]:
        rect(x, 183, 16, 16, color, 3)
        label(x + 25, 198, name, 17)
    label(1038, 198, 'Reads in issue order   ·   width = bytes', 17, '#b1c4d3', 400, 'end')
    for idx, run in enumerate(selected):
        stats = run['stats']
        y = 225 + 113 * idx
        rect(42, y, 996, 1, '#344353')
        label(42, y + 45, ('Snake', 'Optimal')[idx], 21, '#f0f6fa', 700)
        label(42, y + 76, str(stats['misses']) + ' reads', 17, '#b1c4d3')
        reads = [(t[extent] * run['k'], color) for t in run['tiles']
                 for extent, key, color in [('h', 'a_hit', '#68e1e9'), ('w', 'b_hit', '#c1a8ff')]
                 if not t[key]]
        assert sum(v for v, _ in reads) == stats['read_bytes']
        x = 186
        for size, color in reads:
            width = size * 4
            rect(x, y + 30, width - 3, 49, color, 4)
            label(x + (width-3)/2, y + 61, size, 17, '#101825', 700, 'middle')
            x += width
        label(1038, y + 49, str(stats['read_bytes']) + ' B', 30, ('#f0f6fa', '#c4f778')[idx], 700, 'end')
        label(1038, y + 77, str(stats['cycles']) + ' cycles', 18, '#b1c4d3', 400, 'end')
    rect(42, 457, 996, 1, '#344353')
    a, b = (r['stats'] for r in selected)
    reduction = 100 * (1 - b['read_bytes'] / a['read_bytes'])
    label(42, 506, f'{reduction:.1f}% fewer input bytes', 25, '#c4f778', 700)
    label(1038, 505, f"{a['macs']} MACs   ·   identical output   ·   {a['cycles']-b['cycles']} cycles saved",
          19, '#e8f0f6', 400, 'end')
    svg.append('</g></svg>')
    return '\n'.join(svg) + '\n'
