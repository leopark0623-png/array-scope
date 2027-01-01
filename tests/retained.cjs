const assert = require('node:assert/strict')
const html = require('node:fs').readFileSync('retained.html','utf8')
class Element {
  constructor(){this.children=[];this.style={}}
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
n.pick.value=html.match(/<option value="(\d+)"/)[1]
n.data.textContent=html.split('id="data" type="application/json">')[1].split('</script>')[0]
require('node:vm').runInNewContext(html.split('<script>')[1].split('</script>')[0],{
  document:{getElementById:id=>n[id],createElement:()=>new Element()}
})
assert.equal(n.clock.textContent,'CLK 39')
const matrix=table=>table.children.map(row=>row.children.map(c=>Number(c.textContent)))
let positions=0
for(const cut of [66,67]){
  n.pick.value=String(cut)
  n.pick.onchange()
  assert.equal(n.step.value,66)
  assert.match(n.why.textContent,cut===66?/discarded/:/entire matrix/)
  n.old.onclick()
  assert.equal(n.step.value,26)
  n.glitch.onclick()
  assert.match(n.why.textContent,/−11 to −4/)
  n.next.onclick()
  assert.match(n.why.textContent,/recovered/)
  n.back.onclick()
  assert.equal(n.step.value,39)
  n.cut.onclick()
  assert.equal(n.step.value,66)
  n.end.onclick()
  const end=cut===66?82:66
  assert.equal(n.step.value,end)
  for(let t=0;t<=end;t++){
    n.step.value=String(t)
    n.step.oninput()
    assert.equal(n.back.disabled,t===0)
    assert.equal(n.next.disabled,t===end)
    assert.equal(n.timeline.children.length,end+1)
    assert.equal(n.timeline.children[t]['aria-current'],'true')
    const expected=t<26?[]:t<end?[[-11,-22],[33,22]]:
      cut===66?[[-16256,0,16384]]:[[-4,4,22],[-9,6,33]]
    assert.deepEqual(matrix(n.a),expected)
    assert.deepEqual(matrix(n.b),t===39?[[-4,-22],[33,22]]:expected)
    assert.equal(n.left.textContent,n.right.textContent)
    assert.equal(n.b.children.flatMap(r=>r.children).filter(c=>c.className==='bad').length,+(t===39))
    positions++
  }
}
console.log(positions,'consumer replay positions checked in mock DOM')
