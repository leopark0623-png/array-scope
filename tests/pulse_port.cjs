const assert=require('node:assert/strict')
const html=require('node:fs').readFileSync('pulse-port.html','utf8')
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
ids.step.value='1'
require('node:vm').runInNewContext(html.split('<script>')[1].split('</script>')[0],{
  document:{getElementById:id=>ids[id],createElement:()=>new Element()}
})
assert.equal(ids.action.textContent,'Hold reply')
assert.equal(ids.anchor.textContent,'9')
assert.equal(ids.grant.textContent,'37')
ids.fork.onclick()
assert.equal(ids.action.textContent,'Accept grant')
ids.next.onclick()
assert.equal(ids.anchor.textContent,'37')
ids.fork.onclick()
assert.equal(ids.action.textContent,'Cancel')
ids.next.onclick()
assert.equal(ids.anchor.textContent,'9')
assert.equal(ids.scenario.children.length,data.cases.length)
let count=0
for(const [i,c] of data.cases.entries()){
  ids.scenario.value=String(i)
  ids.scenario.onchange()
  assert(ids.prev.disabled)
  for(const [t,r] of c.rows.entries()){
    ids.clock.value=String(t)
    ids.clock.oninput()
    const active=ids.rows.children.filter(x=>x.className==='active')
    assert.equal(active.length,1)
    const cells=active[0].children.map(x=>x.textContent)
    assert.equal(cells[0],String(t))
    assert.equal(cells[2],r[2]+'/'+r[10])
    assert.equal(cells[3],r[11]+'/'+r[5])
    assert.equal(ids.grant.textContent,r[12]?'Overflow':r[11]?String(r[13]):'—')
    assert.equal(ids.anchor.textContent,r[7]===-1?'—':String(r[7]))
    assert.equal(cells[6],ids.action.textContent)
    count++
  }
  assert(ids.next.disabled)
  ids.prev.onclick()
  assert.equal(Number(ids.clock.value),c.rows.length-2)
}
for(const step of [100,1]){
  ids.step.value=String(step)
  ids.step.onchange()
  assert.equal(ids.stats.children.length,4)
  for(const [i,row] of ids.stats.children.entries()){
    const [,w,a,b]=data.stats.filter(r=>r[0]===step)[i]
    assert.deepEqual(row.children.map(x=>Number(x.textContent)),[w,a,b,a-b])
  }
}
console.log('Mock DOM passed for '+count+' edges, both branches and 8 timing comparisons')
