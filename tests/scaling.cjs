const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync('scaling.html','utf8');
const fields=Object.fromEntries([...html.matchAll(/ id="(\w+)"/g)].map(m=>[m[1],{}]));
fields.shape.value=24;
fields.width.value=2;
fields.budget.value=273;
const ctx=vm.createContext({window:{},document:{getElementById:id=>fields[id]}});
vm.runInContext(fs.readFileSync('examples/scale.js','utf8'),ctx);
vm.runInContext(html.split('<script>')[1].split('</script>')[0],ctx);
assert.equal(fields.headline.textContent,'6 × 6 leads by 4 clocks');
fields.plus.onclick();
assert.equal(fields.headline.textContent,'8 × 8 leads by 4 clocks');
fields.minus.onclick();
assert.equal(+fields.budget.value,273);
let checks=0,points=0,clocks=0;
for(const data of ctx.window.scaleData){
 fields.shape.value=data.shape[0];
 fields.width.value=data.width;
 const work=data.shape.reduce((x,y)=>x*y);
 for(const r of data.points){
  assert.equal(r.used,r.p*16*r.slots+r.stage);
  assert.equal(r.cycles,r.compute+r.store+r.load);
  assert.equal(r.compute*r.p*r.p,r.wave+r.clipped+work);
  points++;
  clocks+=r.cycles;
 }
 for(let b=256;b<=320;b++){
  fields.budget.value=b;
  fields.budget.oninput();
  const min=p=>Math.min(...data.points.filter(x=>x.p===p&&x.used<=b).map(x=>x.cycles));
  const times=Array.from({length:Math.floor(b/32)},(_,i)=>min(i+1));
  const delta=min(8)-min(6);
  assert.equal(fields.headline.textContent,delta?(delta>0?6:8)+' × '+(delta>0?6:8)+' leads by '+Math.abs(delta)+' clocks':'Both arrays finish together');
  const displayed=[...fields.rows.innerHTML.matchAll(/<tr [^>]*><td>\d+<\/td><td>([\d,]+)<\/td>/g)].map(m=>Number(m[1].replaceAll(',','')));
  assert.deepEqual(displayed,times);
  assert.equal(fields.winner.textContent,'Fastest at '+b+' B · '+times.flatMap((t,i)=>t===Math.min(...times)?[(i+1)+' × '+(i+1)]:[]).join(' and '));
  assert(!/NaN|undefined|Infinity/.test(fields.chart.innerHTML+fields.cards.innerHTML));
  checks++;
 }
}
assert.deepEqual([checks,points,clocks],[780,687,1362043]);
fields.jump.onclick();
assert.equal(fields.headline.textContent,'8 × 8 leads by 4 clocks');
fields.chart.getBoundingClientRect=()=>({width:640,left:0});
fields.chart.onclick({clientX:66});
assert.equal(fields.headline.textContent,'6 × 6 leads by 68 clocks');
console.log('Verified',checks,'budget and width selections using',points,'design points');
