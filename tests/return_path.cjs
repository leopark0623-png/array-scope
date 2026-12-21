const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const html=fs.readFileSync('return-path.html','utf8');
const csv=fs.readFileSync('examples/return-path.csv','utf8');
const fields={};
for(const [,id] of html.matchAll(/ id="(\w+)"/g))
  fields[id]={setAttribute(k,v){this[k]=v}};
fields.samples.textContent=html.split('type="text/plain">')[1].split('</script>')[0];
assert.equal(fields.samples.textContent,csv);
const context=vm.createContext({document:{getElementById:id=>fields[id]}});
vm.runInContext(html.split('<script>')[1].split('</script>')[0],context);
const rows=csv.trim().split('\n').slice(1);
assert.equal(rows.length,646);
rows.forEach((line,t)=>{
  const [cut,old,drop,ca,cb,a,b,sa,sb,peak]=line.split(',').map(Number);
  assert.equal(t,cut);
  fields.cut.oninput({target:{value:String(t)}});
  assert.equal(fields.clock.textContent,'Clock '+cut);
  assert.equal(fields.marker.x1,t+.5);
  assert.equal(fields.marker.x2,t+.5);
  for(const [key,v] of Object.entries({ca,cb,a,b,sa,sb})){
    const hidden=t===645&&!key.startsWith('c');
    assert.equal(fields[key].textContent,hidden?'—':String(v));
  }
  assert.equal(fields.delta.className,ca===cb?'':ca>cb?'gain':'loss');
  if(old>=0)assert.ok(fields.stale.textContent.includes('clock '+old+' at clock '+drop+'.'));
  assert.equal(peak===2,b<a);
  if(peak===1)assert.equal(ca,cb);
});
assert.equal(fields.wins.textContent,'132 faster');
assert.equal(fields.losses.textContent,'180 slower');
assert.equal(fields.ties.textContent,'334 tied');
fields.plot.getBoundingClientRect=()=>({left:20,width:323});
for(const [key,t] of Object.entries({loss:128,gain:568,same:0,end:645})){
  fields[key].onclick();
  assert.equal(fields.cut.value,t);
  fields.plot.onclick({clientX:20+t/2});
  assert.equal(fields.cut.value,t);
}
console.log('Verified 646 reset selections and four presets');
