const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const html = fs.readFileSync('lanes.html','utf8');
const fields = Object.fromEntries([...html.matchAll(/ id="(\w+)"/g)].map(m=>[m[1],{
  setAttribute(k,v){this[k]=v}
}]));
fields.job.selectedIndex=0;
fields.step.value=7;
fields.cases.textContent=html.match(/application\/json">([^<]*)</)[1];
const runs=JSON.parse(fields.cases.textContent);
const csv=fs.readFileSync('examples/lanes.csv','utf8').trim().split('\n').slice(1)
  .map(line=>line.split(',').map(Number));
vm.runInNewContext(html.split('<script>')[1].split('</script>')[0],{document:{getElementById:id=>fields[id]}});
assert.equal(runs.length,12);
let steps=0, bytes=0;
for(let i=0;i<runs.length;i++){
  const run=runs[i];
  fields.job.selectedIndex=Math.floor(i/4);
  fields.job.onchange();
  if(run.a)fields.a.onclick();
  if(run.b)fields.b.onclick();
  const [m,k,n,a,b,cycles,waits,,,,size]=csv[i];
  assert.deepEqual([24,run.k,run.n,run.a,run.b,run.cycles,run.waits,run.capacity],[m,k,n,a,b,cycles,waits,size]);
  assert.equal(fields.cycles.textContent,cycles);
  assert.equal(fields.waits.textContent,waits);
  assert.equal(fields.size.textContent,size+' B');
  assert.equal(fields.a['aria-pressed'],String(!!a));
  assert.equal(fields.b['aria-pressed'],String(!!b));
  assert.equal((fields.bars.innerHTML.match(/class="chosen"/g)||[]).length,1);
  const w=n===21?5:8;
  assert.equal(run.steps.length,k+8+w-2);
  let next=run.steps[0][0];
  for(const [s,[start,...groups]] of run.steps.entries()){
    assert.equal(next,start);
    next+=groups.length;
    fields.step.value=s;
    fields.step.oninput();
    assert.equal(fields.prev.disabled,s===0);
    assert.equal(fields.next.disabled,s===run.steps.length-1);
    assert.ok(fields.status.textContent.endsWith('clock '+(next-1)));
    const lanes=new Set();
    for(const [r,row] of groups.entries()){
      const ports=new Set();
      for(const [lane,bank,offset,value] of row){
        const col=lane%8, side=lane>>3, q=s-col;
        const addr=side?q*w+col:col*k+q;
        assert.ok(q>=0 && q<k && col<(side?w:8));
        assert.equal(offset,addr);
        assert.equal(bank,(addr+Math.floor(addr/8)*(side?b:a))%8);
        assert.ok(!ports.has(side*8+bank)&&!lanes.has(lane));
        ports.add(side*8+bank);lanes.add(lane);
        const grid=side?fields.top:fields.left;
        const cell=grid.innerHTML.split('</span>')[(r+1)*9+bank+1];
        assert.ok(cell.endsWith('>'+(side?'B':'A')+col+'<small>'+value+'</small>'));
        bytes++;
      }
    }
    assert.equal(lanes.size,[8,w].reduce((sum,d)=>sum+Math.max(0,Math.min(s+1,d)-Math.max(0,s-k+1)),0));
    steps++;
  }
  fields.prev.onclick();fields.next.onclick();
  assert.equal(fields.step.value,run.steps.length-1);
  fields.reset.onclick();
  assert.equal(fields.step.value,7);
}
console.log('Checked '+steps+' logical steps and '+bytes+' displayed grants across 12 runs');
