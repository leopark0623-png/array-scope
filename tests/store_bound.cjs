const assert=require('node:assert/strict')
const html=require('node:fs').readFileSync('store-bound.html','utf8')
class Element {
  constructor(){this.children=[];this.style={}}
  setAttribute(k,v){this[k]=v}
  appendChild(e){this.children.push(e)}
  replaceChildren(){this.children=[]}
}
const n={}
for(const [,id] of html.matchAll(/ id="(\w+)"/g)){
  assert(!n[id])
  n[id]=new Element()
}
n.gap.value='4'
n.data.textContent=html.split('id="data" type="application/json">')[1].split('</script>')[0]
const runs=JSON.parse(n.data.textContent)
require('node:vm').runInNewContext(html.split('<script>')[1].split('</script>')[0],{
  document:{getElementById:id=>n[id],createElement:()=>new Element()}
})
assert.equal(runs.length,33)
assert.equal(n.delay.textContent,11)
n.worst.onclick()
assert.equal(n.gap.value,'33')
assert.equal(n.gap['aria-valuetext'],'Every 64 clocks')
assert.equal(n.delay.textContent,127)
assert.equal(n.tick.textContent,2176)
assert.match(n.detail.textContent,/Input \+ Reader priority/)
n.jump.onclick()
assert.equal(n.tick.textContent,2240)
n.jump.onclick()
assert.equal(n.tick.textContent,2112)
n.next.onclick()
assert.equal(n.tick.textContent,2113)
n.prev.onclick()
assert.equal(n.tick.textContent,2112)
let count=0
for(let j=0;j<=128;j++){
  n.clock.value=String(j)
  n.clock.oninput()
  assert.equal(n.tick.textContent,2112+j)
  assert.equal(n.events.children.length,3)
  assert.equal(n.denials.textContent,1)
  assert.equal(n.idle.textContent,126)
  count++
}
for(const [i,[start,offset,byte,frames]] of runs.slice(0,32).entries()){
  const gap=i+1
  n.gap.value=String(gap)
  n.gap.oninput()
  assert.equal(n.denials.textContent,2)
  assert.equal(n.idle.textContent,3*gap-3)
  assert.equal(n.delay.textContent,3*gap-1)
  assert.equal(n.tick.textContent,start+gap)
  n.jump.onclick()
  assert.equal(n.tick.textContent,start+2*gap)
  assert.match(n.detail.textContent,/Input priority/)
  assert.equal(n.events.children[2].children[2].textContent,'Input + Reader')
  assert.equal(n.clock.max,3*gap)
  for(let t=0;t<=3*gap;t++){
    n.clock.value=String(t)
    n.clock.oninput()
    assert.equal(n.tick.textContent,start+t)
    assert.equal(n.prev.disabled,t===0)
    assert.equal(n.next.disabled,t===3*gap)
    assert.equal(n.events.children.length,4)
    const cell=n.tracks.children[2].children[1].children[t]
    assert.equal(cell.className,(t%gap?'idle':t===0||t===3*gap?'win':'loss')+' pick')
    count++
  }
}
console.log(count,'positions checked in a mock DOM')
