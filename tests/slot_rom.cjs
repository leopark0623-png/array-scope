// Offline event-handler regression. No rendering engine is required.
const assert = require('node:assert/strict')
const html = require('node:fs').readFileSync('slot-rom.html','utf8')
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
ids.runs.textContent=html.split('id="runs" type="application/json">')[1].split('</script>')[0]
const cases=JSON.parse(ids.runs.textContent)
require('node:vm').runInNewContext(html.split('<script>')[1].split('</script>')[0],{
  document:{getElementById:id=>ids[id],createElement:()=>new Element()}
})
const fields=row=>row.cells.slice(1).map(cell=>Number(cell.textContent))
assert.deepEqual(ids.stats.children.map(fields),[[12143,128,337,0],[-4017,0,0,0],[-4017,0,0,4],[-3096,0,0,646]])
assert.equal(ids.delta.textContent,'+128 clocks')
assert.equal(ids.strip.children[3].children[1].textContent,'B×')
ids.share.onclick()
assert.equal(ids.strip.children[3].children[1].textContent,'R')
assert.equal(ids.delta.textContent,'0 clocks')
ids.full.onclick()
assert.match(ids.status.textContent,/Fallback/)
ids.slow.onclick()
assert.match(ids.status.textContent,/Fallback/)
let count=0
for(const [gap,group] of Object.entries(cases)){
  ids.gap.value=gap
  ids.gap.onchange()
  assert.equal(ids.phase.children.length,group.length/2)
  group.forEach(([base,serial,pubs,bytes,decision,free,slow],k)=>{
    ids.phase.value=String(k>>1)
    ids.shift.value=String(k%2)
    for(let i=0;i<4;i++){
      ids.mode.value=String(i)
      ids.mode.onchange()
      const ready=[bytes,bytes,free,slow][i]
      const ref=i===0?serial:base.map((v,j)=>j%2&&ready>=0?pubs[j>>1]:v)
      assert.deepEqual(ids.detail.children.map(fields),ref.map((t,j)=>[base[j],t,t-base[j]]))
      assert.equal(ids.status.textContent.includes('Fallback'),ready<0)
      assert.equal(ids.strip.children.length,16)
      const last=ids.strip.children.flatMap((e,j)=>['B','+','B×'].includes(e.children[1].textContent)?[j+1]:[])
      if(ready>0&&ready<=16){
        assert.equal(last.length,bytes)
        assert.equal(last.at(-1),ready)
      }
      count++
    }
  })
}
assert.equal(count,8960)
console.log(count+' event views, byte strips and four summaries checked in a mock DOM')
