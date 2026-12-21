const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const page=fs.readFileSync('bank-reset.html','utf8');
const csv=fs.readFileSync('examples/bank-reset.csv','utf8');
const element=()=>({children:[],style:{},setAttribute(k,v){this[k]=v},
  set innerHTML(x){assert.equal(x,'');this.children=[]},
  appendChild(b){this.children.push(b)}});
const f=Object.fromEntries([...page.matchAll(/ id="(\w+)"/g)].map(m=>[m[1],element()]));
f.samples.textContent=page.split('type="text/plain">')[1].split('</script>')[0];
assert.equal(f.samples.textContent,csv);
const ctx=vm.createContext({document:{getElementById:id=>f[id],createElement:element}});
vm.runInContext(page.split('<script>')[1].split('</script>')[0],ctx);
let checks=0;
for(const [mode,n] of [['serial',129],['elastic',114]]){
  f[mode].onclick();
  assert.equal(f.slider.max,n);
  const rows=csv.split('\n').filter(l=>l.startsWith(mode+','));
  assert.equal(rows.length,n+1);
  for(const [t,line] of rows.entries()){
    const [,cut,phase,,,issue,prefix,suffix,lost,gen,commit,cost]=line.split(',');
    assert.equal(+cut,t);
    f.slider.oninput({target:{value:cut}});
    assert.equal(f.time.textContent,'Reset at '+t);
    assert.equal(f.phase.textContent,t===n?'Job finished':'Cancels '+phase);
    assert.equal(f.lost.textContent,lost+' B');
    assert.equal(f.finish.textContent,'Clock '+commit);
    assert.equal(f.cost.textContent,cost||'—');
    assert.ok(f.detail.textContent.includes('prefix '+prefix+' B · Pending suffix '+suffix+' B'));
    assert.ok(f.detail.textContent.endsWith(+gen?'retry':'original'));
    if(+issue>=0)assert.ok(f.why.textContent.includes('issued at '+issue+' '));
    assert.equal(f.plot.children[t].className,'selected');
    checks++;
  }
  f.held.onclick();assert.match(f.why.textContent,/blocked/);
  f.split.onclick();assert.match(f.detail.textContent,/suffix 2 B/);
  f.publish.onclick();assert.equal(f.lost.textContent,'80 B');
  f.late.onclick();assert.equal(f.lost.textContent,'0 B');
  f.plot.children[0].onclick();assert.equal(f.slider.value,0);
}
console.log('Verified '+checks+' reset selections against generated CSV');
