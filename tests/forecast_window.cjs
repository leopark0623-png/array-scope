const assert=require('node:assert/strict')
const html=require('node:fs').readFileSync('forecast-window.html','utf8')
class Element {
  constructor(){this.children=[];this.style={}}
  replaceChildren(){this.children=[]}
  append(...nodes){this.children.push(...nodes)}
}
const ids={}
for(const [,id] of html.matchAll(/ id="(\w+)"/g)){
  assert(!ids[id])
  ids[id]=new Element()
}
ids.dataset.textContent=html.split('id="dataset" type="application/json">')[1].split('</script>')[0]
const data=JSON.parse(ids.dataset.textContent)
require('node:vm').runInNewContext(html.split('<script>')[1].split('</script>')[0],{
  document:{getElementById:id=>ids[id],createElement:()=>new Element()}
})
assert.equal(ids.saved.textContent,'15,693')
let count=0
for(let i=0;i<2;i++){
  ids.mode.value=String(i)
  ids.mode.onchange()
  ids.early.onclick()
  assert.equal(ids.saved.textContent,i?'15,015':'15,693')
  assert.equal(ids.table.children.length,6)
  for(let k=0;k<2;k++){
    ids.example.value=String(k)
    ids.example.onchange()
    let previous=Infinity
    for(let t=0;t<=320;t++){
      ids.release.value=String(t)
      ids.release.oninput()
      const saved=Number(ids.saved.textContent.replaceAll(',',''))
      assert(saved<=previous)
      previous=saved
      assert.equal(ids.edge.textContent,String(t))
      const fits=!k && t<=(i?10:17)
      assert.equal(ids.status.className,fits?'ok':'')
      assert(ids.status.textContent.includes(String(k?418:fits?419:502)))
      count++
    }
    assert.equal(previous,0)
  }
  ids.fit.onclick()
  assert.equal(ids.edge.textContent,i?'10':'17')
  assert.equal(ids.status.className,'ok')
  ids.late.onclick()
  assert.equal(ids.status.className,'')
}
console.log('Mock DOM passed for '+count+' release and workload combinations')
