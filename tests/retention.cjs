const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync('retention.html','utf8'),ui={};
for(const [,id] of html.matchAll(/ id="([a-z]+)"/g))
  ui[id]={children:Array.from({length:4},()=>({setAttribute(k,v){this[k]=v}}))};
const ctx=vm.createContext({document:{getElementById:id=>ui[id]}});
vm.runInContext(fs.readFileSync('examples/retain.js','utf8'),ctx);
vm.runInContext(html.split('<script>')[1].split('</script>')[0],ctx);
const runs=vm.runInContext('retained',ctx);
let count=0;
runs.forEach((r,i)=>{
  ui.cases.children[i].onclick();
  assert.equal(ui.cases.children[i]['aria-pressed'],'true');
  assert.equal(ui.peak.textContent,['68 B peak at clock 73','76 B peak at clock 69','87 B peak at clock 91','87 B peak at clock 91'][i]);
  assert.ok(ui.compare.textContent.endsWith([80,88,104,120][i]+' B summed'));
  r.steps.forEach((e,t)=>{
    ui.clock.oninput({target:{value:t}});
    assert.ok(ui.summary.textContent.includes('Clock '+t+' · '+(e[2]+e[3]+e[4]+e[5])+' B live'));
    count++;
  });
  ui.jumps.children[2].onclick();
  if(i<3)assert.ok(ui.state.textContent.includes('discards '+[0,31,48][i]+' B'));
  else assert.ok(ui.jumps.children[2].disabled);
  ui.chart.getBoundingClientRect=()=>({left:10,width:900});
  ui.chart.onclick({clientX:910});
  assert.equal(ui.clock.value,r.steps.length-1);
});
console.log('Verified '+count+' retained output frames');
