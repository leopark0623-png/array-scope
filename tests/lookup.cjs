const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync('lookup.html','utf8'),ui={};
for(const [,id] of html.matchAll(/ id="([a-z]+)"/g))ui[id]={setAttribute(k,v){this[k]=v}};
const ctx=vm.createContext({document:{getElementById:id=>ui[id]}});
for(const name of ['lookup','pressure'])vm.runInContext(fs.readFileSync('examples/'+name+'.js','utf8'),ctx);
vm.runInContext(html.split('<script>')[1].split('</script>')[0],ctx);
const {data,patterns,labels,names}=vm.runInContext('lookup',ctx);
const old=vm.runInContext('pressure',ctx);
assert.deepEqual([...patterns],['001101','000111','001011']);
assert.deepEqual([...names],['original','serial','shared','pair','protected']);
assert.deepEqual(labels,old.labels);
assert.equal(vm.runInContext('waits',ctx),'0010100101011000');
const expected=[[205,283,208,113,144],[680,764,675,677,677],[490,540,510,425,477]];
let count=0;
for(const [p,id] of ['fit','burst','reverse'].entries()){
  const pattern=patterns[p],rows=data[pattern];
  assert.equal(rows.length,60);
  ui[id].onclick();
  assert.equal(ui[id]['aria-pressed'],true);
  for(const [i,[addr,reset,base,events]] of rows.entries()){
    const r=Math.floor(i/10),k=i%5;
    assert.equal(addr,2*parseInt(pattern.repeat(2).slice(r,r+3),2)+reset%2);
    assert.equal(events.length,17);
    ui.start.value=i;ui.start.onchange();
    assert.ok(ui.address.textContent.endsWith('row '+addr+'.'));
    for(const [j,times] of events.entries()){
      assert.equal(times.length,5);
      ui.beat.value=j;ui.beat.onchange();
      const cells=Array.from(ui.detail.innerHTML.matchAll(/<td>(\d+)<\/td>/g),v=>+v[1]);
      const w=+'0010100101011000'[addr];
      times.forEach((v,n)=>{
        assert.equal((v+k)%5,0);
        assert.deepEqual(cells.slice(n*3,n*3+3),[[w,w+1,1,w,w][n],base[n],v]);
        if(p===0&&[0,3,4].includes(n)){
          const prior=old.rows[i],plan={0:0,3:2,4:1}[n];
          assert.equal(v,prior.start+101+prior.trials[plan][1][j].slice(3).reduce((a,b)=>a+b));
        }
        count++;
      });
    }
  }
  for(let d=450;d<=510;d++){
    ui.deadline.value=String(d);ui.deadline.oninput();
    const events=rows.flatMap(row=>row[3]);
    const totals=Array.from(names).map((_,i)=>events.filter(e=>e[i]>d).length);
    const s=ctx.score(rows,d);
    assert.deepEqual([...s.late],totals);
    assert.deepEqual([...s.clean],Array.from(names).map((_,i)=>rows.filter(r=>r[2][i]>d).length));
    assert.equal(s.lost,events.filter(e=>e[0]<=d&&e[3]>d).length);
    assert.equal(s.saved,events.filter(e=>e[0]>d&&e[3]<=d).length);
    assert.equal(ui.split.disabled,!events.some(e=>Math.min(...e)<=d&&Math.max(...e)>d));
    if(s.split){
      ui.split.onclick();
      assert.ok(ui.detail.innerHTML.includes('class="late"')&&ui.detail.innerHTML.includes('class="pass"'));
    }
    if(d===479)expected[p].forEach((v,n)=>{assert.equal(totals[n],v)});
  }
  ui.reset.onclick();assert.equal(ui.deadline.value,'479');
}
console.log('Verified',count,'retry completions and 183 pattern/deadline combinations');
