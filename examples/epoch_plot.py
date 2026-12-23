"""Render the exact budget sweep as a portable SVG."""
def render(rows, risk):
    k, fresh, repeated, lower = max(rows, key=lambda row: row[-1])
    ink, muted, teal, orange = '#102f45', '#435f72', '#007366', '#b8431e'
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="818" '
           'viewBox="0 0 1200 818" role="img" aria-labelledby="title desc">',
           '<title id="title">Net clocks saved over sixteen jobs</title>',
           f'<desc id="desc">A budget of {k} observations maximizes the smaller mean '
           'saving under fresh and repeated receiver words.</desc>',
           '<rect width="1200" height="818" fill="#f6f9fa"/>',
           '<g font-family="DejaVu Sans, sans-serif">']

    def label(x, y, value, size=18, color=muted, weight=400, anchor='start'):
        out.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" '
                   f'font-weight="{weight}" text-anchor="{anchor}">{value}</text>')

    def x(i):
        return 105+59*i

    def y(v):
        return round(414-148*float(v), 2)

    label(52, 52, 'ARRAYSCOPE   /   MEMORY SCHEDULING', 18, teal, 700)
    label(1148, 52, 'SYNTHETIC MODEL   •   16 JOBS', 17, muted, 700, 'end')
    label(50, 110, 'When does another observation pay off?', 42, ink, 700)
    label(52, 150, 'Mean net clocks saved over immediate issue, charging one clock per observed job', 23)
    out.append(f'<rect x="{x(k)-23}" y="183" width="46" height="400" fill="#dceaf1"/>')
    for tick in (1.5, 1, .5, 0, -.5, -1):
        color = ink if tick == 0 else '#cad8df'
        out.append(f'<path d="M105 {y(tick)}H990" stroke="{color}" stroke-width="1.5"/>')
        label(86, y(tick)+6, f'{tick:g}', 18, ink, 400, 'end')
    for i, *_ in rows:
        label(x(i), 608, i, 19, ink, 700 if i == k else 400, 'middle')
    label(546, 642, 'Maximum observations per interval', 20, ink, 700, 'middle')
    for col, title, color in ((1, 'Fresh READY', teal), (2, 'Same READY', orange)):
        points = ' '.join(f'{x(row[0])},{y(row[col])}' for row in rows)
        out.append(f'<polyline points="{points}" stroke="{color}" stroke-width="4" fill="none"/>')
        for row in rows:
            i = row[0]
            radius = 8 if i == k else 5
            out.append(f'<circle cx="{x(i)}" cy="{y(row[col])}" r="{radius}" fill="{color}" '
                       'stroke="white" stroke-width="1.5"/>')
        pos = y(rows[-1][col])
        label(1006, pos-4, title, 18, color, 700)
        label(1006, pos+22, f'{float(rows[-1][col]):+.3f}', 20, color)
    out.append('<rect x="50" y="667" width="1100" height="54" rx="10" fill="#102f45"/>')
    label(75, 702, f'Best lower mean at budget {k}', 21, 'white', 700)
    label(1125, 702, f'Fresh  {float(fresh):+.3f}     /     Same  {float(repeated):+.3f} clocks',
          20, 'white', 400, 'end')
    loss = {r[0]: float(r[5]) for r in risk if r[2] == k}
    label(52, 761, f"With this cap, {loss['fresh']:.1%} of fresh and {loss['repeat']:.1%} of repeated intervals still lose time.",
          21, ink, 700)
    label(52, 793, 'Each of 27 stable patterns and each 24-bit READY word has equal weight.', 18)
    return '\n'.join(out+['</g></svg>', ''])
