// Check all embedded rows and the clock inspector without a browser.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const html = fs.readFileSync('response-restart.html','utf8');
const nodes = Object.fromEntries(Array.from(html.matchAll(/\bid="([\w-]+)"/g), m => [m[1],{}]));
nodes.records.textContent = html.split('id="records">')[1].split('</script>')[0];
nodes.lag.value='24';
nodes.period.value='64';
nodes.clock.value='79';
vm.runInNewContext(html.split('<script>')[1].split('</script>')[0],
                   {document:{getElementById:id=>nodes[id]}});
const data = JSON.parse(nodes.records.textContent);
let inspected=0;
for(const period of [62,64]){
  nodes.period.value=String(period);
  nodes.period.onchange();
  for(let n=1;n<=64;n++){
    nodes.chart.onclick({target:{closest:()=>({dataset:{lag:String(n)}})}});
    const p=data[period][n-1], both=[p.drain,p.tagged];
    const d=p.drain.commit-p.tagged.commit;
    assert.equal(nodes.verdict.textContent,d===0?'Both commit at clock '+p.drain.commit:
      'Tagged commits '+Math.abs(d)+' clocks '+(d>0?'earlier':'later'));
    assert.equal(nodes.chart.innerHTML.match(/<button /g).length,64);
    assert.equal(nodes.chart.innerHTML.match(/aria-pressed="true"/g).length,1);
    const hits=q=>q.grants.filter(t=>t!==15 && (t-15)%period===0).join(', ') || 'None';
    const cells=Array.from(nodes.rows.innerHTML.matchAll(/<td>([^<]+)<\/td>/g),m=>m[1]);
    assert.deepEqual(cells,[q=>q.grants[1],q=>q.drop,q=>q.mac,hits,q=>q.commit,q=>q.peak,q=>q.payload]
                         .flatMap(f=>both.map(f)).map(String));
    for(let t=15;t<=Math.max(...both.map(q=>q.commit));t++){
      nodes.clock.value=t;
      nodes.clock.oninput();
      const labels=nodes.events.textContent.split(' / ');
      both.forEach((q,i)=>{
        for(const [name,yes] of [['reset',t===16],['issue (',q.grants.includes(t)],
          ['discard old reply',q.drop===t],['old reply held',q.stale.includes(t)&&q.drop!==t],
          ['accept new reply',q.live.includes(t)],['commit',q.commit===t],['finished',q.commit<t]])
          assert.equal(labels[i].includes(name),yes);
      });
      inspected++;
    }
  }
}
nodes.loss.onclick();
assert.equal(nodes.verdict.textContent,'Tagged commits 24 clocks later');
assert(nodes.events.textContent.includes('Tagged — issue (24 clock latency)'));
nodes.win.onclick();
assert.equal(nodes.verdict.textContent,'Tagged commits 88 clocks earlier');
assert(nodes.events.textContent.includes('Drain — issue (48 clock latency)'));
console.log('Mock DOM matched 128 policy pairs and',inspected,'clock selections');
