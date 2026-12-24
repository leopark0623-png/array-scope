'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync('refill.html','utf8');
const nodes=new Map(Array.from(html.matchAll(/ id="(\w+)"/g),m=>[m[1],{}]));
const get=id=>nodes.get(id);
get('service').value='open';
get('depth').value='64';
get('tick').value='3';
const data=vm.runInNewContext(fs.readFileSync(html.match(/<script src="([^"]+)"/)[1],'utf8')+
  html.split('<script>')[1].split('</script>')[0]+'\nrefillData',{document:{getElementById:get}});
let count=0;
for(let t=0;t<11;t++){
  get('tick').value=t;
  get('tick').oninput();
  for(const [id,edge] of [['bad',3],['good',5]]){
    assert.equal(get(id+'b').textContent,'B after edge = '+(t===0?'—':t<edge?5:7));
    if(t===10)assert.equal(get(id).textContent,id==='bad'?'Output 35':'Output 31');
  }
}
get('first').onclick();
assert.equal(get('clock').textContent,'3 / 10');
for(const [service,values] of Object.entries(data.cases)){
  get('service').value=service;
  get('opt').checked=false;
  get('service').onchange();
  for(let d=1;d<=129;d++){
    if(d===129){get('opt').checked=true;get('opt').onchange();}
    else{get('depth').value=d;get('depth').oninput();}
    const rows=get('rows').innerHTML.split('</tr>');
    const costs=[];
    for(const [i,key] of ['serial','shared','a-first','dual','ping'].entries()){
      const series=values[key];
      const index=d<129?d-1:series.findIndex(r=>r[0]===Math.min(...series.map(x=>x[0])));
      if(index>=series.length){assert(rows[i].includes('Exceeds'));continue;}
      const [cost,both,,,spill]=series[index];
      const shown=Array.from(rows[i].matchAll(/<td>(?:<b>)?([0-9,]+)/g),m=>+m[1].replaceAll(',',''));
      assert.deepEqual(shown,[index+1,both,spill,cost]);
      costs.push(cost);
      if(d<129)count++;
    }
    assert(get('explain').textContent.includes(Math.min(...costs).toLocaleString('en-US')+' clocks'));
  }
}
assert.equal(count,1152);
console.log(count,'points, both optima and 11 replay edges checked');
