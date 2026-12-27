'use strict';
(() => {
  const get = id => document.getElementById(id);
  const slider = get('brDelay');
  const x = d => 66 + (d - 1) * 6;
  const y = gain => 243 - gain * 11;
  const gaps = key => bufferedReads.map(([a,b], i) => x(i+1)+','+y(a[key]-b[key])).join(' ');
  const publication = gaps('publish'), finish = gaps('finish');

  function draw() {
    const delay = Number(slider.value);
    const [a,b] = bufferedReads[delay-1];
    const gain = a.finish-b.finish;
    get('brValue').textContent = delay+' clocks';
    get('brRows').innerHTML = [a,b].map((r,i) => {
      const cells = [r.arrival,r.reset,r.retire,r.cancelled ? 'Discarded' : 'Accepted',
        r.register[0] < 0 ? 'Empty' : r.register.slice(1).join(', '),r.publish,r.finish];
      return '<tr><th scope="row">'+(i ? 'Bounded' : 'Ordered')+'</th>'+
        cells.map(v => '<td>'+v+'</td>').join('')+'</tr>';
    }).join('');
    get('brNote').textContent = 'At delay '+delay+', bounded priority saves '+
      (a.publish-b.publish)+' clocks to publish and '+gain+' to finish. '+
      'After publication the trace needs '+(a.finish-a.publish)+' more clocks in ordered mode and '+
      (b.finish-b.publish)+' in bounded mode.';
    get('brPlot').innerHTML = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 330" role="img" aria-labelledby="brTitle">
<title id="brTitle">Clocks saved by bounded priority at delay ${delay}. Publication 13, joint completion ${gain}.</title>
<rect width="900" height="330" rx="10" fill="#102f42"/>
<g font-family="sans-serif" fill="white">
<text x="26" y="35" font-size="21" font-weight="bold">Clocks saved by read priority</text>
<text x="874" y="35" font-size="16" text-anchor="end">Trace delay ${delay}  ·  Joint gain ${gain}</text>
<path stroke="#426071" d="M66 100H828 M66 188H828 M66 243H828"/>
<g font-size="15" text-anchor="end">${[13,5,0].map(v=>`<text x="52" y="${y(v)+5}">${v}</text>`).join('')}</g>
<polyline points="${finish}" fill="none" stroke="#68dfc4" stroke-width="6"/>
<polyline points="${publication}" fill="none" stroke="#ffd18c" stroke-width="3" stroke-dasharray="8 5"/>
<path stroke="white" stroke-width="1.5" d="M${x(delay)} 82V251"/>
<circle cx="${x(delay)}" cy="${y(gain)}" r="6" fill="#102f42" stroke="white" stroke-width="3"/>
<text x="828" y="81" text-anchor="end" fill="#ffd18c">Matrix publication · 13 throughout</text>
<text x="828" y="221" text-anchor="end" fill="#68dfc4">Matrix and trace · 0 from delay 55</text>
<g font-size="15" text-anchor="middle">${[1,20,42,55,80,100,128].map(v=>`<text x="${x(v)}" y="271">${v}</text>`).join('')}
<text x="447" y="306" fill="#c5dce6">Trace read delay in wall clocks</text></g></g></svg>`;
  }
  slider.oninput = draw;
  draw();
})();
