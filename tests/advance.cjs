// Compare every display mode with direct multiplication at each active PE.
const assert=require('node:assert/strict'), fs=require('node:fs'), vm=require('node:vm');
const html=fs.readFileSync('advance.html','utf8');
const nodes={};
for(const [,id,rest] of html.matchAll(/ id="(\w+)"([^>]*)>/g)){
  assert(!nodes[id]);
  nodes[id]={checked:rest.includes('checked'),value:rest.match(/value="(\d+)"/)?.[1],style:{}};
}
const ctx=vm.createContext({document:{getElementById:id=>nodes[id]}});
vm.runInContext(fs.readFileSync(html.match(/<script src="([^"]+)"/)[1],'utf8'),ctx);
vm.runInContext(html.split('<script>')[1].split('</script>')[0],ctx);
const {control,runs}=vm.runInContext('advanceData',ctx);
assert.equal(nodes.first.textContent,'Clock 4');
assert.equal(nodes.single.textContent,'1001 / 1001');
function direct(schedule,mode,mask){
  let step=0, bit=0, trace='0';
  for(const go of schedule){
    if(go==='1'){
      for(const [i,[r,c]] of [[0,0],[0,3],[3,3]].entries()){
        const q=step-r-c;
        if(!(mask&(1<<i))||q<0||q>=4)continue;
        const a=mode&&r===0&&q===3?-128:(r+q)%2?-3:127;
        const b=(q+c)%2?5:-1;
        bit^=(a*b)&1;
      }
      step++;
    }
    trace+=bit;
  }
  return trace;
}
const schedules=[];
for(let i=0;i<16384;i++){
  const s=i.toString(2).padStart(14,'0');
  if(s.split('1').length===11)schedules.push(s);
}
for(let mode=0;mode<2;mode++){
  nodes.even.checked=!!mode;
  nodes.odd.checked=!mode;
  for(let mask=0;mask<8;mask++){
    const ref=direct(control,mode,mask), bad=direct('11101111111000',mode,mask);
    const counts=new Map();
    for(const s of schedules){
      const bits=direct(s,mode,mask);
      counts.set(bits,1+(counts.get(bits)||0));
    }
    if(mask===7){
      assert.equal(runs[mode].reference,ref);
      assert.equal(runs[mode].fault,bad);
      assert.equal(runs[mode].distinct,counts.size);
      assert.equal(runs[mode].unique,[...counts.values()].filter(v=>v===1).length);
    }
    ['a','b','c'].forEach((id,i)=>nodes[id].checked=!!(mask&(1<<i)));
    for(let t=0;t<=14;t++){
      nodes.edge.value=t;
      nodes.edge.oninput();
      assert.equal(nodes.distinct.textContent,counts.size);
      assert.equal(nodes.single.textContent,[...counts.values()].filter(v=>v===1).length+' / 1001');
      assert(nodes.status.textContent.startsWith('Expected bit '+ref[t]+' · Recorded bit '+bad[t]));
      assert(nodes.detail.textContent.startsWith(counts.get(bad)+' '));
      assert(!/undefined|NaN/.test(nodes.wave.innerHTML));
      assert.equal(nodes.values.innerHTML.split('<tr ').length,4);
    }
  }
  nodes.a.checked=false;
  nodes.restore.onclick();
  assert.equal(nodes.a.checked,true);
}
console.log('2 stimuli × 8 tap masks × 1,001 control schedules, 240 clock views checked');
