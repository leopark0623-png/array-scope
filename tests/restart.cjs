const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync('restart.html','utf8'),ui={};
for(const [,id] of html.matchAll(/ id="([a-z]+)"/g))
  ui[id]={setAttribute(k,v){this[k]=v},children:Array.from({length:5},()=>({setAttribute(k,v){this[k]=v}}))};
const ctx=vm.createContext({document:{getElementById:id=>ui[id]}});
vm.runInContext(fs.readFileSync('examples/restart.js','utf8'),ctx);
vm.runInContext(html.split('<script>')[1].split('</script>')[0],ctx);
for(let i=0;i<=48;i++){
  ui.cut.oninput({target:{value:String(i)}});
  assert.equal(ui.number.textContent,'Clock '+i);
  assert.equal(ui.title.textContent,i===17?'Different source row':i===29?'Original failure reproduced':
    i===48?'Reset missed the job':'No register error');
  assert.equal(ui.plot.innerHTML.match(/ chosen/g).length,1);
}
[17,28,29,30,188].forEach((t,i)=>{
  ui.jump.children[i].onclick();
  assert.equal(ui.jump.children[i]['aria-pressed'],'true');
  assert.equal(ui.number.textContent,'Clock '+t);
  if(t===17)assert.match(ui.effect.textContent,/A\[4,1\].*-46.*25/);
  if(t===29)assert.match(ui.effect.textContent,/A\[6,1\].*-38.*37/);
  if(t===188)assert.match(ui.effect.textContent,/never starts/);
});
assert.match(ui.values.innerHTML,/261.*186/);
console.log('Checked 49 reset positions and five shortcuts');
