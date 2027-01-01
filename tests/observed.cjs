const assert = require('node:assert/strict')
const html = require('node:fs').readFileSync('observed.html','utf8')
class Element {
  constructor(){ this.children=[]; this.style={} }
  appendChild(e){ this.children.push(e) }
  replaceChildren(){ this.children=[] }
  setAttribute(k,v){ this[k]=v }
}
const n={}
for (const [,id] of html.matchAll(/ id="(\w+)"/g)) {
  assert(!n[id])
  n[id]=new Element()
}
n.pick.value=html.match(/<option value="(\d+)"/)[1]
n.data.textContent=html.split('id="data" type="application/json">')[1].split('</script>')[0]
const data=JSON.parse(n.data.textContent)
require('node:vm').runInNewContext(html.split('<script>')[1].split('</script>')[0],{
  document:{getElementById:id=>n[id],createElement:()=>new Element()}
})
assert.equal(n.clock.textContent,'CLK 106')
let positions=0
for (const [key,diff,fire,last] of [['105',106,121,129],['98',99,113,113],['policy',97,97,105]]) {
  n.pick.value=key
  n.pick.onchange()
  assert.equal(n.step.max,last)
  assert.equal(n.cut.disabled,key==='policy')
  if(key!=='policy'){
    n.cut.onclick()
    assert.equal(n.step.value,+key)
    assert.match(n.note.textContent,/Reset/)
    n.next.onclick()
    assert.match(n.note.textContent,/Armed/)
    n.back.onclick()
    assert.equal(n.step.value,+key)
  }
  n.fire.onclick()
  assert.equal(n.step.value,fire)
  n.first.onclick()
  assert.equal(n.step.value,diff)
  for(let t=94;t<=last;t++){
    n.step.value=String(t)
    n.step.oninput()
    assert.equal(n.clock.textContent,'CLK '+t)
    assert.equal(n.back.disabled,t===94)
    assert.equal(n.next.disabled,t===last)
    for (const [j,card,lane] of [[0,n.a,n.laneA],[1,n.b,n.laneB]]) {
      const row=data[key][j][t-94]
      const values=card.children.filter((_,i)=>i%2).map(e=>e.textContent)
      assert.equal(lane.children.length,last-93)
      const bar=lane.children[t-94]
      if (!row) {
        assert.equal(values[1],'ended')
        assert.equal(bar.style.visibility,'hidden')
        continue
      }
      assert.equal(bar['aria-current'],'true')
      assert.equal(bar.className==='on',row[6])
      assert.deepEqual(values,[String(row[1]),row[2]+(row[3]==='-'?'':' '+row[3]),
        String(+row[4]),String(+row[5]),row[6]?'yes':'no',row[7]+' B',
        row[8]===-1?'none':String(row[8])])
    }
    positions++
  }
}
console.log(positions,'receiver replay positions checked in mock DOM')
