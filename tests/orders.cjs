const assert=require('node:assert/strict'), vm=require('node:vm'), fs=require('node:fs');
const html=fs.readFileSync('orders.html','utf8'), nodes=new Map();
for(const [,id] of html.matchAll(/ id="([a-z]+)"/g))nodes.set(id,{innerHTML:"",children:[]});
const elem=id=>nodes.get(id);
elem('stage').value='5';
elem('route').value="best";
elem('due').value="38";
elem('budget').value="8";
const ctx=vm.createContext({document:{getElementById:elem},assert});
vm.runInContext(fs.readFileSync('examples/orders.js','utf8'),ctx);
vm.runInContext(html.split('<script>')[1].split('</script>')[0],ctx);
const records=fs.readFileSync('examples/orders.csv','utf8').trim().split('\n').slice(1);
assert.equal(records.length,312);
ctx.records=records;
ctx.sizing=fs.readFileSync('examples/sizing.csv','utf8').trim().split('\n').slice(1);
assert.equal(ctx.sizing.length,208);
vm.runInContext(`
assert.equal(get('safe').textContent,'4 / 24');
assert.equal(compare,'1023');
assert.ok(get('first').innerHTML.includes('1 of 651'));
assert.ok(get('second').innerHTML.includes('0 of 651'));
assert.equal(digits.join(''),'222200');
assert.equal(effects(compare,digits).join(''),'222000');
for(stage=0;stage<=8;stage++)for(const key of keys){
  for(let i=0;i<729;i++){
    const delta=effects(key,decode(i));
    assert.equal(sum(delta),time(key,i)-time(key,0));
    assert.ok(delta.every((v,j)=>v>=0 && v<=decode(i)[j]));
  }
}
stage=5;
for(const line of sizing){
  const [b,d,minimum,path,worst,previous]=line.split(',');
  const i=tables.findIndex(r=>r[+b][0].worst<=+d);
  assert.equal(i,minimum===''?-1:+minimum);
  if(i>=0){
    assert.equal(tables[i][+b][0].key,path.replaceAll(' ',''));
    assert.equal(tables[i][+b][0].worst,+worst);
  }
  if(i!==0)assert.equal(tables[i<0?8:i-1][+b][0].worst,+previous);
}
get("apply").onclick();
assert.equal(stage,4);
get("stage").value=3;get("stage").oninput();
assert.equal(get('safe').textContent,'0 / 24');
get('reset').onclick();
for(const line of records){
  const [key,b,base,worst,n]=line.split(',');
  const v=rows[+b].find(x=>x.key===key);
  assert.equal(v.n,+n);
  assert.equal(v.base,+base);
  assert.equal(v.worst,+worst);
  assert.equal(time(key,v.script),+worst);
  get("route").value=key;
  get("budget").value=b;
  get("budget").oninput();
  assert.equal(compare,key);
  assert.ok(get("second").innerHTML.includes('>'+worst+'</span>'));
}
get('route').value="best";
for(let b=0;b<=12;b++){
  get('grid').onclick({target:{closest:()=>({dataset:{budget:b}})}});
  assert.equal(compare,b===8||b===12?'1023':'3102');
  for(let d=30;d<=45;d++){
    get("due").value=d;get("due").oninput();
    const safe=records.filter(r=>+r.split(',')[1]===b&&+r.split(',')[3]<=d).length;
    assert.equal(get("safe").textContent,safe+' / 24');
  }
}
get("reset").onclick();
get("clear").onclick();
assert.equal(sum(digits),0);
get("beats").onclick({target:{closest:()=>({dataset:{read:3}})}});
assert.equal(digits.join(''),'000100');
get('worst').onclick();
assert.equal(digits.join(''),'222200');
`,ctx);
console.log('Order explorer checked 157,464 simulations, 312 order bounds and 208 deadline settings');
