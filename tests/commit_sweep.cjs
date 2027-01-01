// Offline event-handler regression. No rendering engine is required.
const assert = require('node:assert/strict')
const html = require('node:fs').readFileSync('commit-sweep.html','utf8')
class Element {
  constructor(){this.children=[]; this.cells=this.children}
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
ids.runs.textContent=html.split('id="runs">')[1].split('</script>')[0]
const {runs,gaps,slots,start}=JSON.parse(ids.runs.textContent)
for(const [,id,options] of html.matchAll(/<select id="(\w+)"[^>]*>(.*?)<\/select>/g))
  ids[id].value=(options.match(/value="(\d+)" selected/) || options.match(/value="(\d+)"/))[1]
require('node:vm').runInNewContext(html.split('<script>')[1].split('</script>')[0],{
  document:{getElementById:id=>ids[id],createElement:()=>new Element()}
})
const numbers=row=>row.cells.slice(1).map(cell=>Number(cell.textContent))
assert.deepEqual(numbers(ids.summary.children[0]),[-12,1,8,14,44])
assert.deepEqual(numbers(ids.summary.children[1]),[9,1,1,8,24])
assert.deepEqual(numbers(ids.summary.children[2]),[82,9,0,16,50])
assert.deepEqual(numbers(ids.detail.children[3]),[130,139,9])
let count=0
for(let p=0;p<3;p++){
  ids.policy.value=String(p)
  ids.policy.onchange()
  assert.deepEqual(ids.strip.children.flatMap((x,k)=>x.className==='on'?[k]:[]),slots[p])
  for(let g=0;g<5;g++){
    ids.group.value=String(g)
    ids.group.onchange()
    assert.equal(ids.grid.children.length,33)
    for(const [k,tile] of ids.grid.children.entries()){
      const i=g===2?k+66:g<2?k*2+g:99+k*2+(g-3)
      const a=runs[0][i], b=runs[p][i]
      tile.onclick()
      assert.equal(tile['aria-pressed'],'true')
      assert.equal(ids.grid.children.filter(x=>x['aria-pressed']==='true').length,1)
      assert.equal(ids.case.textContent,'Gap '+gaps[k]+' · reader requested at clock '+start[i])
      assert.equal(Number(tile.children[1]),b[2]-a[2])
      assert.deepEqual(ids.detail.children.map(numbers),[0,3,1,2].map(j=>[a[j],b[j],b[j]-a[j]]))
      count++
    }
  }
}
console.log(count+' schedule and case selections passed')
