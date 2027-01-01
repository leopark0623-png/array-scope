const assert = require('node:assert/strict')
const html = require('node:fs').readFileSync('fair-bus.html','utf8')
const nodes = {}
for (const [,id] of html.matchAll(/ id="(\w+)"/g)){
  assert(!nodes[id])
  nodes[id]={selectedIndex:0}
}
nodes.data.textContent=html.split('id="data" type="application/json">')[1].split('</script>')[0]
require('node:vm').runInNewContext(html.split('<script>')[1].split('</script>')[0], {
  document:{getElementById:id=>nodes[id]}
})
assert.equal(nodes.clock.value,62)
const data=JSON.parse(nodes.data.textContent)
let checked=0
for (const [i,[read,write,pair]] of data.entries()){
  nodes.scenario.selectedIndex=i
  nodes.scenario.onchange()
  const [a,b]=pair.map(r=>r.length)
  assert.deepEqual([a,b],[[117,105],[113,115],[132,104]][i])
  assert.deepEqual([...nodes.summary.innerHTML.matchAll(/<b>(-?\d+)<\/b>/g)].map(m=>Number(m[1])),[a,b,a-b])
  const collisions=[]
  for (let t=0;t<Math.max(a,b);t++){
    nodes.clock.value=String(t)
    nodes.clock.oninput()
    const focus=nodes.rows.innerHTML.split('<tr class="focus">')
    assert.equal(focus.length,2)
    const line=focus[1].split('</tr>')[0]
    assert(line.startsWith('<th>'+t+'</th>'))
    const expected=[]
    for(const run of pair){
      const row=run[t]
      for(const k of [1,2]){
        const value=row?.[k]
        const pattern=k===1?read:write
        const lost=value && !row[k+2] && pattern[t%pattern.length]==='1'
        if(lost)collisions.push(t)
        expected.push(value?value+(lost?' ×':row[k+2]?' ✓':''):'–')
      }
    }
    expected.push(pair[1][t]?.[5]?'Yes':'–')
    assert.deepEqual([...line.matchAll(/<td[^>]*>([^<]*)<\/td>/g)].map(m=>m[1]),expected)
    checked++
  }
  nodes.next.onclick()
  assert.equal(nodes.clock.value,Math.max(a,b)-1)
  for(const t of new Set(collisions)){
    nodes.jump.onclick()
    assert.equal(nodes.clock.value,t)
  }
  nodes.clock.value='0'
  nodes.prev.onclick()
  assert.equal(nodes.clock.value,0)
}
console.log(checked,'clock positions and collision jumps verified')
