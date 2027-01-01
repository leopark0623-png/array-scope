// Exercise all selector positions without a rendering engine.
const assert = require('node:assert/strict')
const html = require('node:fs').readFileSync('tail.html','utf8')
class Element {
  constructor(){ this.children=[] }
  replaceChildren(){ this.children=[] }
  append(...args){ this.children.push(...args) }
}
const ids = {}
for(const [,id] of html.matchAll(/ id="(\w+)"/g)){
  assert(!ids[id])
  ids[id]=new Element()
}
ids.captures.textContent=html.split('id="captures" type="application/json">')[1].split('</script>')[0]
const data=JSON.parse(ids.captures.textContent)
require('node:vm').runInNewContext(html.split('<script>')[1].split('</script>')[0],{
  document:{getElementById:id=>ids[id],createElement:()=>new Element()}
})
const result=()=>[ids.fixed,ids.fire,ids.gain].map(x=>Number(x.textContent))
assert.deepEqual(result(),[610,608,2])
assert.match(ids.cost.textContent,/Request at 618.*618, adjusted service at 626.*8 clocks later/)
ids.delay.value=1
ids.delay.oninput()
assert.deepEqual(result(),[610,609,1])
ids.max.onclick()
assert.deepEqual(result(),[234,229,5])
ids.wrap.onclick()
assert.deepEqual(result(),[34,32,2])
for(let a=0;a<32;a++){
  ids.phase.value=String(a)
  ids.phase.oninput()
  for(let d=0;d<=8;d++){
    ids.delay.value=String(d)
    ids.delay.oninput()
    const fixed=data[a].find(t=>t>=a)
    const chosen=data[(d+1)*32+a]
    const fire=chosen.find(t=>t>=a)
    assert.deepEqual(result(),[fixed,fire,fixed-fire])
    for(const lag of [1,8,48]){
      ids.next.value=String(lag)
      ids.next.oninput()
      const t=fixed+lag
      assert.deepEqual(ids.cost.textContent.match(/\d+/g).slice(0,3).map(Number),
        [t,data[a].find(x=>x>=t),chosen.find(x=>x>=t)])
    }
    const frames=ids.frames.children
    assert.equal(frames.length,3)
    const slots=frames.flatMap(f=>f.children[2].children)
    assert.equal(slots.length,96)
    assert.deepEqual(slots.flatMap((s,i)=>s.className.includes('new')?[i]:[]),chosen)
    assert.equal(slots.findIndex(s=>s.className.includes('fire')),fire)
    assert.equal(slots.findIndex(s=>s.className.includes('arm')),a)
  }
}
console.log('288 gate views and three presets passed in a mock DOM')
