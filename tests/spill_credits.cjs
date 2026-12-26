'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const read=p=>fs.readFileSync(p,'utf8'),html=read('trace-reader.html');
const nodes=new Map([...html.matchAll(/ id="(\w+)"/g)].map(m=>[m[1],{selectedIndex:0}]));
const get=id=>nodes.get(id);
const scripts=[...html.matchAll(/<script src="(examples\/spill_credits[^"]*)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,2);
const data=vm.runInNewContext(scripts.join('\n')+'\nspillCredits',{document:{getElementById:get}});
const file='examples/spill_credits.svg',plot=()=>get('creditChart').innerHTML;
if(process.argv.includes('--write'))fs.writeFileSync(file,plot()+'\n');
assert.equal(read(file),plot()+'\n');
assert.match(plot(),/32 clocks later/);
get('creditMode').selectedIndex=1;
get('creditMode').onchange();
assert.match(plot(),/1 clock earlier/);
for(const [i,key] of ['witness','held','original'].entries()){
  get('creditCase').selectedIndex=i;
  get('creditCase').onchange();
  for(const mode of [0,1]){
    get('creditMode').selectedIndex=mode;
    get('creditMode').onchange();
    const [base,peak,rows]=data[mode][key];
    for(let n=0;n<3;n++){
      get('creditDepth').selectedIndex=n;
      get('creditDepth').onchange();
      assert.doesNotMatch(plot(),/NaN|undefined|Infinity/);
      for(const [t] of rows.slice(n*3,n*3+3).concat([[base]]))
        assert.ok(plot().includes('>'+t+'</text>'));
      assert.equal(plot().includes('would overflow'),peak>n+1);
      const counts=get('creditSummary').textContent.split('settings at this depth')[1].match(/\d+/g);
      assert.equal(counts.map(Number).reduce((a,b)=>a+b),450);
    }
  }
}
console.log('18 credit policy comparisons checked');
