const assert = require('node:assert/strict')
const html = require('node:fs').readFileSync('producer-banks.html','utf8')
class Element {
  constructor(){this.children=[]}
  appendChild(e){this.children.push(e);return e}
  replaceChildren(){this.children=[]}
  setAttribute(k,v){this[k]=v}
  stepDown(){this.value=String(Number(this.value)-1)}
  stepUp(){this.value=String(Number(this.value)+1)}
}
const n={}
for(const [,id] of html.matchAll(/ id="(\w+)"/g)){
  assert(!n[id])
  n[id]=new Element()
}
n.data.textContent=html.split('id="data" type="application/json">')[1].split('</script>')[0]
n.clock.value='82'
const data=JSON.parse(n.data.textContent)
require('node:vm').runInNewContext(html.split('<script>')[1].split('</script>')[0],{
  document:{getElementById:id=>n[id],createElement:()=>new Element()}
})
assert.equal(data.length,189)
assert.equal(n.delta.textContent,24)
assert.equal(n.detail.textContent,'Reader blocked · 2 banks bank wait · 3 banks published')
n.next.onclick()
assert.equal(n.tick.textContent,83)
assert.match(n.detail.textContent,/Reader released/)
n.prev.onclick()
assert.equal(n.tick.textContent,82)
n.tie.onclick()
assert.equal(n.delta.textContent,0)
assert.equal(n.wait.textContent,'1 clk')
assert.equal(n.mask.children.length,63)
for(const [width,mask,grants,a,b] of data){
  n.width.value=String(width)
  n.width.onchange()
  const choice=n.grid.children[parseInt(mask,2)-1]
  choice.onclick()
  assert.equal(choice['aria-pressed'],'true')
  assert.equal(n.mask.value,mask)
  assert.equal(n.release.textContent,'t'+grants.at(-1))
  assert.equal(n.delta.textContent,a[0]-b[0])
  assert.equal(n.wins.textContent,({1:59,2:19,4:3})[width]+' of 63 finish earlier')
  for(let t=67;t<=106;t++){
    n.clock.value=String(t)
    n.clock.oninput()
    assert.equal(n.prev.disabled,t===67)
    assert.equal(n.next.disabled,t===106)
    for(const [lane,run] of [[n.two,a],[n.three,b]]){
      assert.equal(lane.children.length,40)
      assert.equal(lane.children[t-67].className,(run[3][t-67]||'')+' selected')
    }
  }
}
n.slow.onclick()
assert.equal(n.mask.value,'000001')
console.log('189 paired traces × 40 clock positions and presets passed in a mock DOM')
