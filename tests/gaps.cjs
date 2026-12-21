const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync('gaps.html','utf8');
const fields=Object.fromEntries([...html.matchAll(/ id="(\w+)"/g)].map(m=>[m[1],{}]));
fields.shift.value=-1;fields.a.value=2;fields.b.value=42;fields.cap.value=273;
const g={fillRect(){},strokeRect(){},fillText(){},getImageData(){return {}},putImageData(){}};
fields.map.getContext=()=>g;
fields.map.getBoundingClientRect=()=>({width:704,top:0,left:0});
const ctx=vm.createContext({document:{getElementById:id=>fields[id]},Math,Number});
vm.runInContext(html.split('<script>')[1].split('</script>')[0],ctx);
assert.equal(fields.result.textContent,'Tie at 2018 clocks');
assert.match(fields.summary.textContent,/wins 2011 · Ties 5/);
assert.match(fields.worst.textContent,/2022 .*2019/);
fields.drain.onclick();
assert.equal(fields.result.textContent,'8 × 8 wins by 4 clocks');
assert.match(fields.ledger.innerHTML,/Drain<\/td><td>1<\/td><td>0/);
fields.beat.onclick();
assert.match(fields.summary.textContent,/wins 2016 · Ties 0/);
fields.tie.onclick();
fields.map.onclick({clientX:149,clientY:149});
assert.equal(fields.result.textContent,'8 × 8 wins by 2 clocks');
fields.map.onclick({clientX:49,clientY:49});
assert.equal(fields.result.textContent,'6 × 6 wins by 1 clock');
for(let b=256;b<=274;b++){
 fields.cap.value=b;fields.cap.oninput();
 assert(!/NaN|undefined/.test(fields.summary.textContent+fields.ledger.innerHTML));
}
const csv=fs.readFileSync('examples/holes.csv','utf8').trim().split('\n').slice(1);
let count=0;
for(const line of csv){
 const [k,p,s,,n,min,max,w,t,l,total]=line.split(',').map(Number);
 let best=Infinity,worst=0,wins=0,ties=0,cases=0,sum=0;
 for(let a=-1;a<63;a++)for(let b=a<0?-1:a+1;b<64;b++){
  if(Number(a>=0)+Number(b>=0)!==k)continue;
  const x=ctx.run(p,s,a,b),small=ctx.run(6,52,a,b);
  assert.equal(x.t,x.clean+x.wait+x.lost+x.drain);
  wins+=Number(x.t<small.t);ties+=Number(x.t===small.t);
  sum+=x.t;best=Math.min(best,x.t);worst=Math.max(worst,x.t);cases++;
 }
 assert.deepEqual([cases,best,worst,wins,ties,cases-wins-ties,sum],[n,min,max,w,t,l,total]);
 count+=cases;
}
assert.equal(count,76997);
console.log('Verified',count,'browser schedules grouped by stage and loss count');

// Aggregate checks can miss a permutation of the heatmap. Compare each
// position and each counter with the batch driver when a log is supplied.
if(process.argv[2]){
 const log=fs.readFileSync(process.argv[2],'utf8').trim().split('\n');
 let i=0;
 for(let a=-1;a<63;a++)for(let b=a<0?-1:a+1;b<64;b++){
  for(const p of [6,8])for(let s=0;s<=(p===6?52:18);s+=2){
   const x=ctx.run(p,s,a,b,true);
   const blocked=x.wait+x.rows.reduce((sum,row)=>sum+row[4],0);
   assert.deepEqual(log[i++].split(' ').map(Number),
                    [a,b,p,s,x.t,blocked,x.drain,2*x.early]);
  }
 }
 assert.equal(i,log.length);
 assert.equal(i,count);
 console.log('Matched',i,'individual C++ records including waits, drain and bytes');
}

fields.before.onclick();
assert.equal(fields.result.textContent,'8 × 8 wins by 2 clocks');
assert.match(fields.why.textContent,/734/);
fields.after.onclick();
assert.equal(fields.result.textContent,'6 × 6 wins by 1 clock');
assert.match(fields.why.textContent,/78 05/);
assert.match(fields.summary.textContent,/wins 2008 · Ties 5 · 6 × 6 wins 3/);
assert.match(fields.phase.textContent,/Write 26 and 47/);
fields.shift.value=0;
fields.shift.oninput();
assert.match(fields.summary.textContent,/wins 2016/);
fields.tie.onclick();
assert.equal(fields.shiftText.textContent,'Off');

const summary=fs.readFileSync('examples/shifts.csv','utf8').trim().split('\n').slice(1);
assert.equal(summary.length,192);
for(const line of summary){
 const [d,s,...expected]=line.split(',').map(Number);
 const log=process.argv[3]?fs.readFileSync(process.argv[3]+'/'+d+'.txt','utf8').trim().split('\n'):null;
 if(log)assert.equal(log.length,8064);
 let low=Infinity,high=-Infinity,wa,wb,m6=0,m8=0,u=0,v=0,w=0,t=0,n=0;
 for(let a=0;a<63;a++)for(let b=a+1;b<64;b++){
  const x=ctx.run(6,52,a,b,!!log,d),y=ctx.run(8,s,a,b,!!log,d),lead=x.t-y.t;
  for(const r of [x,y]){
   assert.equal(r.t,r.clean+r.wait+r.lost+r.drain+r.stores);
   if(log){
    const blocked=r.wait+r.stores+r.rows.reduce((sum,row)=>sum+row[4],0);
    const small=r===x;
    assert.deepEqual(log[4*n+(small?0:s/2-6)].split(' ').map(Number),
      [a,b,small?6:8,small?52:s,r.t,blocked,r.drain,2*r.early,r.stores]);
   }
  }
  if(lead<low){low=lead;wa=a;wb=b}
  high=Math.max(high,lead);w+=Number(lead>0);t+=Number(lead===0);
  m6=Math.max(m6,x.t);m8=Math.max(m8,y.t);u+=x.t;v+=y.t;n++;
 }
 assert.deepEqual([n,w,t,n-w-t,low,high,wa,wb,m6,m8,u,v],expected);
}
console.log('Verified all 64 write shifts at three staging sizes',process.argv[3]?'against individual logs':'against CSV summaries');

fields.loss.onclick();
assert.equal(fields.result.textContent,'6 × 6 wins by 1 clock');
assert.match(fields.summary.textContent,/wins 1983 · Ties 30 · 6 × 6 wins 3/);
assert.match(fields.why.textContent,/40 clocks for writes versus 35/);
fields.cap.value=275;fields.cap.oninput();
assert.match(fields.why.textContent,/One byte/);
assert.equal(fields.result.textContent,'6 × 6 wins by 1 clock');
fields.fix.onclick();
assert.equal(fields.result.textContent,'8 × 8 wins by 9 clocks');
assert.match(fields.summary.textContent,/wins 2016 · Ties 0/);
fields.shift.value=0;fields.shift.oninput();
assert.equal(fields.shiftText.textContent,'+0');
fields.tie.onclick();
assert.equal(fields.result.textContent,'Tie at 2018 clocks');
const failures=[];
let smallest=Infinity;
for(let a=0;a<64;a++)for(let b=a;b<64;b++){
 const ticks=(p,s)=>ctx.run(p,s,a,b,false,-2).t;
 const x=ticks(6,52),y=ticks(8,18);
 if(x<y)failures.push([a,b]);
 assert.equal(y,ticks(8,19));
 smallest=Math.min(smallest,x-ticks(8,20));
}
assert.deepEqual(failures,[[17,30],[17,31],[17,32]]);
assert.equal(smallest,7);
console.log('Verified 2,080 write-only patterns, odd capacity and three reversals');
