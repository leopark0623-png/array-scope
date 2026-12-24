'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync('split-k.html','utf8');
const nodes=new Map(Array.from(html.matchAll(/ id="(\w+)"/g),m=>[m[1],{}]));
const get=id=>nodes.get(id);
get('capacity').value='2048';get('mode').value='open';get('depth').value='96';
const data=vm.runInNewContext(fs.readFileSync(html.match(/<script src="([^"]+)"/)[1],'utf8')+
  html.split('<script>')[1].split('</script>')[0]+'\nsweep',{document:{getElementById:get}});
assert.equal(get('difference').textContent,'82 clocks saved vs. widest');
let count=0;
for(const cap of Object.keys(data)){
  get('capacity').value=cap;
  get('capacity').onchange();
  for(const mode of ['open','paced']){
    get('mode').value=mode;get('mode').onchange();
    const rows=data[cap][mode], costs=rows.map(r=>r[0]);
    const winners=Array.from(costs,(x,i)=>x===Math.min(...costs)?i+1:0).filter(Boolean);
    assert.equal(winners.at(-1)-winners[0]+1,winners.length);
    get('best').onclick();assert.equal(get('depth').value,winners[0]);
    get('fit').onclick();assert.equal(get('depth').value,(cap-256)/16);
    get('wide').onclick();assert.equal(get('depth').value,rows.length);
    rows.forEach(([cycles,wait,kept,spill],i)=>{
      get('depth').value=String(i+1);get('depth').oninput();
      assert.equal(get('cost').textContent,cycles.toLocaleString('en-US')+' clocks');
      const cells=Array.from(get('details').innerHTML.matchAll(/<td>([0-9,]+)<\/td>/g),m=>Number(m[1].replaceAll(',','')));
      assert.equal(cells[4],kept);assert.equal(cells[6],spill);assert.equal(cells[14],wait);
      assert.equal(cells[10]+cells[12]+wait+1184,cycles);
      const width=Array.from(get('bar').innerHTML.matchAll(/width:([0-9.]+)%/g),m=>+m[1]).reduce((a,b)=>a+b,0);
      assert(Math.abs(width-100*cycles/Math.max(cycles,costs.at(-1)))<1e-7);
      count++;
    });
  }
}
assert.equal(count,736);
console.log(count,'depth selections checked');
