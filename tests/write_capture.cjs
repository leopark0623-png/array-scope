const assert=require('node:assert/strict'), fs=require('node:fs'), vm=require('node:vm');
const html=fs.readFileSync('write-capture.html','utf8');
const nodes={};
for(const [,id] of html.matchAll(/ id="(\w+)"/g)){
  assert(!nodes[id]);
  nodes[id]={setAttribute(key,value){this[key]=value}};
}
const context=vm.createContext({document:{getElementById:id=>nodes[id]}});
vm.runInContext(fs.readFileSync(html.match(/<script src="([^"]+)"/)[1],'utf8'),context);
vm.runInContext(html.split('<script>')[1].split('</script>')[0],context);
const {records,clean}=JSON.parse(JSON.stringify(vm.runInContext('captureData',context)));
assert.equal(records.length,322);
const status=()=>nodes.status.textContent;
const count=()=>nodes.causes.innerHTML.split('<li>').length-1;
const submit=text=>{nodes.input.value=text;nodes.decode.onclick()};
for(const w of [5,6,8]){
  nodes['w'+w].onclick();
  assert.equal(nodes['w'+w]['aria-pressed'],'true');
  nodes.pair.onclick();
  const pair=nodes.input.value;
  nodes.flip.onclick();
  assert.equal(nodes.input.value===pair,w===5);
  assert.equal(count(),w===5?2:1);
  assert.match(nodes.causes.innerHTML,/Recorder bit 1/);
  nodes.many.onclick();
  assert.equal(count(),w===8?1:4);
  nodes.reset.onclick();
  assert.equal(status(),'Match');
  const table=new Map();
  for(const [t,z,v] of records){
    const key=t+':'+v[w];
    table.set(key,1+(table.get(key)||0));
  }
  let unique=0, mixed=0;
  for(let i=0;i<records.length;i++){
    nodes.incident.value=String(i);
    nodes.incident.onchange();
    const [t,z,words]=records[i];
    const delta=clean[w][t]^words[w], alias=(delta&(delta-1))===0;
    const expected=table.get(t+':'+words[w])+Number(alias);
    assert.equal(count(),expected);
    assert.equal(status(),expected===1?'Unique':'Ambiguous');
    assert.equal(nodes.strip.innerHTML.split('class="bad"').length,2);
    assert(nodes.causes.innerHTML.includes(z.map(x=>'('+Math.floor(x/4)+','+(x%4)+')').join(' + ')));
    if(z.length===2){
      unique+=Number(expected===1);
      mixed+=Number(alias);
    }
    submit(nodes.input.value.toLowerCase().replaceAll(' ','\n'));
    assert.equal(count(),expected);
  }
  assert.equal(unique,({5:13,6:15,8:258})[w]);
  assert.equal(mixed,w===5?63:0);
  for(let t=0;t<15;t++)for(let b=0;b<w;b++){
    const a=clean[w].slice();
    a[t]^=1<<b;
    submit(a.map(v=>v.toString(16).padStart(2,'0')).join(' '));
    assert(nodes.causes.innerHTML.includes('Recorder bit '+b+' flipped'));
    assert.equal(count(),1+(table.get(t+':'+a[t])||0));
  }
  for(const bad of ['','<b>','00 '.repeat(14),'00 '.repeat(16),'zz '.repeat(15),
                   (1<<w).toString(16)+' 00'.repeat(14)]){
    submit(bad);
    assert.equal(status(),'Invalid input');
    assert.equal(count(),0);
    assert.equal(nodes.strip.innerHTML,'');
    assert(!nodes.mesh.innerHTML.includes('class="hit"'));
  }
  nodes.reset.onclick();
  submit('01 00 '+nodes.input.value.slice(6));
  assert.equal(status(),'Unexplained');
}
console.log('3 widths × 322 write cases, 285 flips, manual replay and invalid inputs passed');
