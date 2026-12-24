'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync('return-lane.html','utf8');
const nodes=new Map(Array.from(html.matchAll(/ id="(\w+)"/g),m=>[m[1],{}]));
const get=id=>nodes.get(id);
for(const [id,value] of Object.entries({clock:37,policy:3,phase:0,delay:11})) get(id).value=value;
const data=vm.runInNewContext(fs.readFileSync(html.match(/<script src="([^"]+)"/)[1],'utf8')+
  html.split('<script>')[1].split('</script>')[0]+'\nlaneData',{document:{getElementById:get}});
let win=0,loss=0,tie=0;
for(let p=0;p<4;p++){
  get('phase').value=p;
  get('phase').onchange();
  for(let d=1;d<=64;d++){
    get('delay').value=d;
    get('delay').oninput();
    const bars=[...get('chart').innerHTML.matchAll(/<strong>(\d+) clocks · (\d+) B/g)];
    const row=data.grid[p][d-1];
    assert.equal(bars.length,4);
    bars.forEach((b,i)=>assert.deepEqual([+b[1],+b[2]],Array.from(row[i])));
    const diff=row[2][0]-row[0][0];
    assert(get('delta').textContent.includes(diff<0?'fewer':diff?'more':'tie'));
    if(diff<0)win++;else if(diff>0)loss++;else tie++;
  }
}
assert.deepEqual([win,tie,loss],[16,192,48]);
for(const [id,word] of [['win','fewer'],['loss','more'],['tie','tie']]){
  get(id).onclick();
  assert(get('delta').textContent.includes(word));
}
for(let i=1;i<=3;i++){
  get('policy').value=i;
  get('policy').onchange();
  for(let t=35;t<=51;t++){
    get('clock').value=t;
    get('clock').oninput();
    const row=data.detail[i].lane.find(r=>r[0]===t);
    const accepted=row&&row[4]?(row[3]?'P'+row[1]:'S'+row[2]):data.detail[i].spills.includes(t)?'S':'·';
    assert.equal(get('scope').innerHTML.split('<b>Accept</b>')[1].match(/ hot">([^<]+)/)[1],accepted);
    assert(!/undefined|NaN/.test(get('scope').innerHTML));
  }
}
get('next').onclick();
assert.equal(get('at').textContent,'Clock 51');
get('prev').onclick();
assert.equal(get('at').textContent,'Clock 50');
get('turn').onclick();
assert.match(get('explain').textContent,/S0 wins/);
get('fire').onclick();
assert.match(get('explain').textContent,/P1 transfers/);
get('fault').onclick();
assert.match(get('scope').innerHTML,/fault hot">S0/);
console.log('256 timing comparisons and 51 cursor positions checked');
