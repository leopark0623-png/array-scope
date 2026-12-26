'use strict';
(() => {
  const get = id => document.getElementById(id);
  const ids = get('coolIDs'), group = get('coolGroup'), example = get('coolExample');
  const names = ['Eager', 'Head', 'Spare', 'Cooldown'];
  const labels = ['Matched schedules', 'One reset', 'Short gap', 'Long gap', 'Stress test'];

  function plot(stats) {
    const ink = '#15394a', green = '#006e63';
    const max = Math.max(1, ...stats.map(s => s.worst));
    const svg = [
      '<svg xmlns="http://www.w3.org/2000/svg" width="840" height="360" viewBox="0 0 840 360" role="img">',
      '<title>Worst gap in clocks for ' + ids.value + ' IDs, ' + labels[group.value] + '</title>',
      '<rect width="840" height="360" rx="12" fill="#f0f5f6"/>',
      '<g font-family="DejaVu Sans, sans-serif">'
    ];
    function text(x, y, value, size=15, color=ink, weight=500, anchor='start') {
      svg.push('<text x="'+x+'" y="'+y+'" fill="'+color+'" font-size="'+size+
               '" font-weight="'+weight+'" text-anchor="'+anchor+'">'+value+'</text>');
    }
    text(26, 35, 'Worst gap to the fastest policy on each input', 22, ink, 700);
    text(26, 62, labels[group.value]+'   /   '+stats[0].count+' inputs   /   '+ids.value+
         ' physical IDs   /   Two response slots', 15, '#446471');
    stats.forEach(({worst}, i) => {
      const y = 105+i*51, color = i===3 ? green : '#4b687e';
      text(26, y+5, names[i], 16, color, 700);
      svg.push('<rect x="155" y="'+(y-12)+'" width="538" height="24" fill="#dce7e9" rx="4"/>');
      svg.push('<rect x="155" y="'+(y-12)+'" width="'+(538*worst/max)+'" height="24" fill="'+color+'" rx="4"/>');
      text(808, y+5, worst+' clocks', 16, color, 700, 'end');
    });
    const c = stats[3];
    text(26, 315, 'Cooldown compared with Eager', 16, green, 700);
    text(26, 340, c.faster+' faster   /   '+(c.count-c.faster-c.slower)+' tied   /   '+c.slower+
         ' slower     ·     Lower bars mean less time lost.', 15);
    return svg.join('')+'</g></svg>';
  }

  function table(rows) {
    return rows.map((cells,i) => '<tr><th scope="row">'+names[i]+'</th><td>'+
      cells.join('</td><td>')+'</td></tr>').join('');
  }

  function render() {
    const {stats, examples} = cooldownStudy[ids.value][group.value];
    get('coolChart').innerHTML = plot(stats);
    const saved = stats[0].total - stats[3].total;
    get('coolSummary').textContent = 'Across '+stats[0].count+' inputs, Cooldown takes '+
      (saved ? Math.abs(saved)+(saved>0 ? ' fewer' : ' more')+' joint clocks in total than Eager.'
             : 'the same total joint time as Eager.');
    get('coolTotals').innerHTML = table(stats.map(s =>
      [(s.total/s.count).toFixed(2), s.peak, (s.matrix/s.count).toFixed(2), s.waits, s.wasted]));
    const {input:[first, retry, ready], resets, results} = examples[example.value];
    get('coolInput').textContent = 'First read '+first+' · Retry '+retry+' · Ready '+ready+
      ' · Reset edges '+resets.join(', ');
    get('coolResults').innerHTML = table(results);
  }
  ids.onchange = group.onchange = example.onchange = render;
  render();
})();
