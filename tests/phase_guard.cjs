// Offline event-handler regression. No rendering engine is required.
const assert = require('node:assert/strict')
const html = require('node:fs').readFileSync('phase-guard.html','utf8')
class Element {
  constructor(){this.style={}; this.children=[]; this.cells=this.children}
  replaceChildren(){this.children.length=0}
  append(...args){this.children.push(...args)}
  setAttribute(k,v){this[k]=v}
  insertCell(){const el=new Element();this.append(el);return el}
  insertRow(){return this.insertCell()}
}
const ids = {}
for(const [,id] of html.matchAll(/ id="(\w+)"/g)){
  assert(!ids[id])
  ids[id]=new Element()
}
ids.events.textContent=html.split('id="events" type="application/json">')[1].split('</script>')[0]
const cases=JSON.parse(ids.events.textContent)
require('node:vm').runInNewContext(html.split('<script>')[1].split('</script>')[0],{
  document:{getElementById:id=>ids[id],createElement:()=>new Element()}
})
const fields=row=>row.cells.slice(1,4).map(cell=>Number(cell.textContent))
assert.deepEqual(ids.stats.children.map(fields),[[4651,129,1729],[-215,0,0],[-5061,0,0]])
assert.equal(ids.delta.textContent,'+129 clocks')
ids.safe.onclick()
assert.equal(ids.delta.textContent,'0 clocks')
ids.gain.onclick()
assert.equal(ids.delta.textContent,'-7 clocks')
ids.worst.onclick()
let count=0
for(const [g,rows] of Object.entries(cases)){
  ids.gap.value=g
  ids.gap.onchange()
  assert.equal(ids.phase.children.length,rows.length/2)
  rows.forEach((entry,i)=>{
    ids.phase.value=String(i>>1)
    ids.shift.value=String(i%2)
    for(let p=0;p<3;p++){
      ids.policy.value=String(p)
      ids.policy.onchange()
      const a=entry[1], b=p?a.slice():entry[2]
      if(p)entry[p+2].forEach((t,j)=>{b[3*j]=t})
      assert.deepEqual(ids.detail.children.map(fields),a.map((v,j)=>[v,b[j],b[j]-v]))
      assert.equal(ids.stats.children[p].className,'hot')
      assert.ok(ids.mask.textContent.includes((p?entry[4+p]:[3,11,18,27]).join(', ')))
      count++
    }
  })
}
assert.equal(count,6720)
console.log(count+' phase selections and three presets passed with a mock DOM')
const stress=[[[-3127,108,275],[-3981,0,0]],[[-5061,0,0],[-4017,0,0]],[[-5941,60,226],[-4011,0,0]]]
stress.forEach((expected,i)=>{
  ids.error.value=String(i)
  ids.error.onchange()
  assert.deepEqual(ids.drift.children.map(fields),expected)
})
console.log('Three phase error summaries passed')
