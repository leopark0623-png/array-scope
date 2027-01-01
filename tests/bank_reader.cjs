const assert = require('node:assert/strict')
const html = require('node:fs').readFileSync('bank-reader.html','utf8')
class Element {
  constructor(){this.children=[]}
  appendChild(e){this.children.push(e);return e}
  insertRow(){return this.appendChild(new Element())}
  insertCell(){return this.insertRow()}
  replaceChildren(){this.children=[]}
  setAttribute(k,v){this[k]=v}
}
const n={}
for(const [,id] of html.matchAll(/ id="(\w+)"/g)){
  assert(!n[id])
  n[id]=new Element()
}
n.pick.selectedIndex=0
n.data.textContent=html.split('id="data" type="application/json">')[1].split('</script>')[0]
const data=JSON.parse(n.data.textContent)
assert.equal(data.length,html.match(/<option>/g).length)
require('node:vm').runInNewContext(html.split('<script>')[1].split('</script>')[0],{
  document:{getElementById:id=>n[id],createElement:()=>new Element()}
})
assert.equal(n.clk.textContent,'CLK 66')
let samples=0
for(const [i,run] of data.entries()){
  n.pick.selectedIndex=i
  n.pick.onchange()
  const end=[67,65,70,76,66][i]
  assert.equal(n.step.max,end)
  assert.equal(n.swap.disabled,end<66)
  n.start.onclick()
  assert.equal(n.step.value,64)
  n.next.onclick()
  assert.equal(n.step.value,65)
  n.prev.onclick()
  assert.equal(n.step.value,64)
  n.swap.onclick()
  assert.equal(n.step.value,Math.min(66,end))
  n.last.onclick()
  assert.equal(n.step.value,end)
  assert.match(n.note.textContent,[/both jobs/,/before publication/,/different job/,/both jobs/,/first acceptance/][i])
  assert(n.cost.textContent.includes([16,0,64,160,0][i]+' byte-clocks'))
  for(let t=64;t<=end;t++){
    n.step.value=String(t)
    n.step.oninput()
    assert.equal(n.prev.disabled,t===64)
    assert.equal(n.next.disabled,t===end)
    assert.equal(n.visible.textContent,'Job '+Number(t>=66))
    assert.equal(n.hold.textContent,(t>=66 && t<end?16:0)+' B')
    assert.equal(n.lane.children[t-64]['aria-current'],'true')
    assert.equal(n.grant.textContent,run.mask[t%run.mask.length]==='1'?'Accepted':'Stalled')
    for(const [table,beats] of [[n.left,run.safe],[n.right,run.faulty]]){
      const cells=table.children.flatMap(r=>r.children)
      const words=beats.filter(b=>b[0]<=t && b[4]).flatMap(b=>b[6])
      assert.equal(cells.length,4)
      assert.deepEqual(cells.map(c=>c.textContent),words.map(String).concat(Array(4-words.length).fill('·')))
      if(table===n.left) assert.deepEqual(words,[-11,-22,33,22].slice(0,words.length))
    }
    samples++
  }
}
console.log(samples,'reader replay positions passed in mock DOM')
