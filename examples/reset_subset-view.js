'use strict';
(() => {
  const get = id => document.getElementById(id);
  const {inputs, rows, shortest, matches} = resetStudy;
  const boxes = inputs.resets.map(t => get('edge'+t));
  const teal = '#006460', navy = '#103345', muted = '#486674';
  const signed = n => n > 0 ? '+' + n : String(n);

  function plot(selected) {
    const title = 'Spare minus Eager in clocks. Selected resets: ' + (selected.edges.join(', ') || 'none');
    const parts = [
      '<svg xmlns="http://www.w3.org/2000/svg" width="840" height="638" viewBox="0 0 840 638" role="img">',
      '<title>' + title + '</title>',
      '<rect width="840" height="638" fill="#f3f7f7" rx="10"/>',
      '<g font-family="DejaVu Sans, sans-serif" text-anchor="middle">'
    ];
    function label(x, y, value, fill=navy, size=14, weight=500) {
      parts.push('<text x="'+x+'" y="'+y+'" fill="'+fill+'" font-size="'+size+
                 '" font-weight="'+weight+'">'+value+'</text>');
    }
    label(420, 32, 'Three schedules delay both outputs', navy, 21, 700);
    label(420, 58, 'Filled dots mark resets. Positive values mean Spare finishes later than Eager.', muted);
    const columns = [97, 151, 205, 259, 376, 502, 618, 750];
    [...inputs.resets, 'Matrix', 'Delivery', 'Joint', 'Match'].forEach((v, i) =>
      label(columns[i], 92, v, muted, 14, 700));
    rows.forEach((row, i) => {
      const y = 116 + i*30;
      const active = row === selected;
      const bg = active ? navy : row.match ? '#c9efe7' : i%2 ? '#eaf0f1' : '#ffffff';
      const ink = active ? '#ffffff' : navy;
      parts.push('<rect x="12" y="'+(y-14)+'" width="816" height="28" rx="5" fill="'+bg+'"/>');
      if (active) label(42, y+5, '›', '#80ead5', 20, 700);
      inputs.resets.forEach((t, j) => {
        const fill = row.edges.includes(t) ? ink : 'none';
        parts.push('<circle cx="'+columns[j]+'" cy="'+y+'" r="5" fill="'+fill+
                   '" stroke="'+(active ? ink : '#71919b')+'"/>');
      });
      const [eager, spare] = row.clocks;
      spare.forEach((v, j) => label(columns[j+4], y+5, signed(v-eager[j]), ink, 15));
      label(columns[7], y+5, row.match ? 'YES' : 'no', active ? ink : row.match ? teal : muted,
            14, row.match ? 700 : 400);
    });
    label(420, 613, 'No three-reset subset matches. The shortest match keeps only edge 67.', teal, 15, 700);
    return parts.join('') + '</g></svg>';
  }

  function render() {
    const kept = inputs.resets.filter((_, i) => boxes[i].checked);
    const selected = rows.find(r => r.edges.join() === kept.join());
    get('subsetStatus').textContent = (selected.match ? 'Match' : 'No match') +
      ' · Resets at ' + (kept.join(', ') || 'no edges') + ' · ' + matches + ' of ' +
      rows.length + ' subsets preserve the original rankings.';
    get('subsetRows').innerHTML = selected.clocks.map((times, i) =>
      '<tr><th scope="row">' + (i ? 'Spare' : 'Eager') + '</th><td>' +
      times.join('</td><td>') + '</td></tr>').join('');
    get('subsetEvents').innerHTML = selected.issues.map((times, i) =>
      '<tr><th scope="row">' + (i ? 'Spare' : 'Eager') + '</th>' +
      times.map((t, j) => '<td>' + t + ' → ' + selected.deliveries[i][j] + '</td>').join('') +
      '</tr>').join('');
    get('subsetChart').innerHTML = plot(selected);
  }

  function select(edges) {
    boxes.forEach((box, i) => { box.checked = edges.includes(inputs.resets[i]); });
    render();
  }
  boxes.forEach(box => { box.onchange = render; });
  get('subsetSeed').onclick = () => select(inputs.resets);
  get('subsetMin').onclick = () => select(shortest);
  render();
})();
