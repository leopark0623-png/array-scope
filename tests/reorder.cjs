const assert=require('node:assert/strict');
const fs=require('node:fs');
const cp=require('node:child_process');
const vm=require('node:vm');
const page=fs.readFileSync('reorder.html','utf8');
const fields={};
for(const [,key] of page.matchAll(/ id="(\w+)"/g))
 fields[key]={style:{},setAttribute(k,v){this[k]=v}};
fields.captures.textContent=page.split('id="captures">')[1].split('</script>')[0];
const data=JSON.parse(fields.captures.textContent);
vm.runInNewContext(page.split('<script>')[1].split('</script>')[0],
                   {document:{getElementById:k=>fields[k]}});
let total=0;
assert.deepEqual(Object.keys(data),['contention','stream','blocked','reuse']);
for(const [key,study] of Object.entries(data)){
 const input=fs.readFileSync('examples/reorder-'+key+'.txt','utf8');
 assert.equal(input.split('\n')[0].split(' ').pop(),study.ready);
 fields[key].onclick();
 for(let depth=1;depth<=4;depth++){
  const ref=JSON.parse(cp.execFileSync('build/late',['--window',String(depth),study.consume],
                                       {input,encoding:'utf8'}));
  fields['w'+depth].onclick();
  assert.equal(fields['cost'+depth].textContent,ref.finish+1);
  const run=study.runs[depth-1];
  assert.deepEqual(run.result,ref.c);
  assert.equal(run.gaps,ref.gap_clocks);
  assert.equal(run.rows.length,ref.trace.length);
  ref.trace.forEach((e,t)=>{
   total++;
   fields.cut.oninput({target:{value:String(t)}});
   assert.deepEqual(run.rows[t],[e.issue,e.offer,e.action,e.retire,e.advance,e.gap,e.guard,
                                  e.ring,e.cells[0][4]]);
   const label=sent=>'D'+ref.trace[sent].issue;
   assert.equal(fields.clock.textContent,'Clock '+t+' / '+ref.quiet);
   assert.equal(fields.sum.textContent,e.cells[0][4]);
   assert.equal(fields.retire.textContent,e.advance?(e.retire<0?'Flush':label(e.retire)):'Hold');
   assert.equal(fields.port.textContent.trim(),e.offer<0?e.action:e.action+' '+label(e.offer));
   assert.equal(fields.issue.textContent,e.issue<0?(e.guard?'Tag busy':'—'):'D'+e.issue);
   const slots=fields.slots.innerHTML.split('</div>');
   assert.equal(slots.length,depth+1);
   e.ring.forEach(([sent,filled],i)=>{
    assert.ok(slots[i].includes(sent<0?'Free':label(sent)+' '+(filled?'filled':'waiting')+'</b>Issued at '+sent));
   });
  });
  fields.track.getBoundingClientRect=()=>({left:30,width:100});
  fields.track.onclick({clientX:30});
  assert.equal(fields.cut.value,0);
  fields.next.onclick();assert.equal(fields.cut.value,1);
  fields.prev.onclick();assert.equal(fields.cut.value,0);
  fields.last.onclick();assert.equal(fields.cut.value,ref.quiet);
  assert.equal(fields.message.textContent,'Final result '+JSON.stringify(ref.c));
 }
}
const rows=fs.readFileSync('examples/reorder.csv','utf8').trim().split('\n').slice(1);
const sums=[0,0,0,0],compare=[0,0,0];
const pairs=new Set();
for(const line of rows){
 const [m,p,...values]=line.split(',');
 pairs.add(m+p);
 const times=values.slice(0,4).map(Number);
 times.forEach((t,i)=>sums[i]+=t);
 compare[Math.sign(times[3]-times[1])+1]++;
}
assert.equal(pairs.size,896);
assert.deepEqual(sums,[27104,20388,18240,17408]);
assert.deepEqual(compare,[729,139,28]);
console.log('Verified '+total+' ring states against C++, 16 timelines and 896 matched workloads');
