const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync('bank.html','utf8'),ui={};
function node(tag){
  return {tag,style:{},children:[],appendChild(n){this.children.push(n)},setAttribute(k,v){this[k]=v}};
}
for(const [,id] of html.matchAll(/ id="([a-z]+)"/g))ui[id]=node('div');
ui.jumps.children=Array.from({length:4},()=>node('button'));
const ctx=vm.createContext({document:{getElementById:id=>ui[id],createElement:node}});
vm.runInContext(fs.readFileSync('examples/bank.js','utf8'),ctx);
vm.runInContext(html.split('<script>')[1].split('</script>')[0],ctx);
const buttons=ui.map.children.filter(x=>x.tag==='button');
assert.equal(buttons.length,113);
assert.equal(ui.count.textContent,'26 / 113');
for(const b of buttons){
  b.onclick();
  assert.equal(buttons.filter(n=>n['aria-pressed']==='true').length,1);
  assert.equal(b['aria-pressed'],'true');
  assert.equal(ui.bytes.innerHTML.includes('class="bad"'),b.className==='bad');
  assert.equal(ui.verdict.textContent.includes('changes'),b.className==='bad');
}
ui.jumps.children.forEach((b,i)=>{
  b.onclick();
  assert.match(ui.events.innerHTML,[/4 clocks after/,/wins over a ready write/,/wins over commit/,/before reset/][i]);
  assert.match(ui.verdict.textContent,[/32 to 57376/,/32 to 57376/,/12 and 32/,/-16256 and -8192/][i]);
});
console.log('Verified 113 bank selections and four boundary shortcuts');
