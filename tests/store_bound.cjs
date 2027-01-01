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
n.policy.textContent=html.split('id="policy" type="application/json">')[1].split('</script>')[0]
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
for(const [i,[start,offset,byte,cap,cases]] of runs.slice(0,32).entries()){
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
for(const [i,[start,offset,byte,cap,cases]] of runs.entries()){
  const gap=i===32?64:i+1
  n.gap.value=String(i+1)
  n.gap.oninput()
  n.late.onclick()
  assert.equal(n.pair.children[1].className,'active')
  if(gap===32)assert.deepEqual(n.pair.children.map(r=>r.children.map(x=>x.textContent)),
    [[1536,1632,1728,3298],[1537,1568,1792,3298]])
  const last=gap===64?128:gap
  assert.equal(n.late['aria-pressed'],'true')
  assert.equal(n.delay.textContent,last-1)
  assert.equal(n.denials.textContent,Number(gap===64))
  assert.equal(n.clock.max,last)
  assert(n.comparison.textContent.includes('Predicted grant '+(start+last)+'.'))
  assert(n.comparison.textContent.includes('Latest possible grant '+cap+'.'))
  for(let t=0;t<=last;t++){
    n.clock.value=String(t)
    n.clock.oninput()
    assert.equal(n.tick.textContent,start+t)
    assert.equal(n.next.disabled,t===last)
    assert.equal(n.events.children.length,gap===64?3:2)
    const cell=n.tracks.children[2].children[1].children[t]
    assert.equal(cell.className,(t%gap?'idle':t===0||t===last?'win':'loss')+' pick')
    count++
  }
  n.jump.onclick()
  assert.equal(n.tick.textContent,start)
  assert.match(n.detail.textContent,/priority to Input\./)
  n.early.onclick()
  assert.equal(n.early['aria-pressed'],'true')
  assert.equal(n.delay.textContent,cap-start-1)
}
console.log(count,'positions checked in a mock DOM')

const {sweep,plan}=JSON.parse(n.policy.textContent)
assert.equal(sweep.length,33)
assert.equal(plan.length,8)
for(const [i,pair] of sweep.entries()){
  n.gap.value=String(i+1)
  n.gap.oninput()
  const rows=n.milestones.children
  assert.equal(rows.length,8)
  for(const [j,x] of pair.entries()){
    const expected=[x.grant,x.reader,x.last[1],x.pubs[1],x.launch,x.first,x.last[2],x.finish]
    assert.deepEqual(rows.map(r=>r.children[j+1].textContent),expected)
    assert(n.transfer.textContent.includes(x.finish+' → '+x.changed))
  }
  for(const row of rows){
    const [,a,b,d]=row.children.map(v=>v.textContent)
    assert.equal(a-b,d)
  }
}
n.three.onclick()
assert.match(n.reason.textContent,/329 and 323/)
n.thirty.onclick()
assert.match(n.reason.textContent,/input at 2752/)
n.seven.onclick()
assert.match(n.reason.textContent,/8 clocks earlier/)
for(const [finish,gap,mask] of plan){
  n.length.value=String(mask.length)
  n.length.onchange()
  assert.equal(n.worstGap.textContent,gap)
  assert.equal(n.budget.textContent,mask.length/8)
  assert.equal(n.fitted.textContent,finish)
  assert.equal(n.slots.children.map(c=>Number(Boolean(c.className))).join(''),mask)
  assert.equal(n.slots.children[finish%mask.length].className,'hit')
  assert.equal(n.slots.children.filter(c=>c.className==='hit').length,1)
}
console.log('33 stage comparisons and 8 publication masks checked')
