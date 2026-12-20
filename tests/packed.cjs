const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync('packed.html','utf8'),elements={};
for(const [,id] of html.matchAll(/ id="([a-z]+)"/g))
  elements[id]={children:Array.from({length:3},()=>({setAttribute(k,v){this[k]=v}}))};
const ctx=vm.createContext({document:{getElementById:id=>elements[id]}});
vm.runInContext(fs.readFileSync('examples/packed.js','utf8'),ctx);
vm.runInContext(html.split('<script>')[1].split('</script>')[0],ctx);
for(let i=0;i<3;i++){
  elements.sizes.children[i].onclick();
  assert.ok(elements.shape.textContent.includes(i===2?'5 × 3 × 5':'8 × 6 × 8'));
  assert.ok(elements.rows.innerHTML.includes(i===2?'>4</td>':'>7</td>'));
  for(let j=0;j<3;j++){
    elements.detail.children[j].onclick();
    assert.equal(elements.detail.children[j]['aria-pressed'],'true');
    assert.ok(elements.legend.textContent.startsWith('Clock '+[170,110,45][i]+' '));
    assert.ok(elements.mesh.innerHTML.includes(j?'-38 × 0':'37 × 0'));
    assert.ok(elements.beat.innerHTML.includes(j===1?'>-38<':'>37<'));
    assert.equal(elements.mesh.innerHTML.split('Outside').length-1,5);
  }
}
console.log('Checked 9 packed replay views');
