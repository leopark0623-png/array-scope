// Event-handler checks for the offline page, without a layout engine.
const assert=require('node:assert/strict')
const html=require('node:fs').readFileSync('batch-recovery.html','utf8')
class Element {
  constructor(){this.children=[]}
  append(child){this.children.push(child)}
  replaceChildren(){this.children=[]}
}
const ids={}
for(const [,name] of html.matchAll(/ id="(\w+)"/g)){
  assert(!ids[name])
  ids[name]=new Element()
}
ids.events.textContent=html.split('id="events" type="application/json">')[1].split('</script>')[0]
const data=JSON.parse(ids.events.textContent)
require('node:vm').runInNewContext(html.split('<script>')[1].split('</script>')[0],{
  document:{getElementById:id=>ids[id],createElement:()=>new Element()}
})
const summary=()=>[ids.base,ids.early,ids.safe].map(x=>Number(x.textContent))
assert.deepEqual(summary(),[410,426,410])
assert.match(ids.story.textContent,/247, 256, 265, 274/)
ids.queue.onclick()
assert.deepEqual(summary(),[442,450,442])
ids.win.onclick()
assert.equal(summary()[0]-summary()[2],8)
assert.equal(Object.keys(data).length,147)
for(const [key,rows] of Object.entries(data)){
  const [idle,period,phase]=key.split('-')
  ids.idle.value=idle
  ids.idle.onchange()
  ids.period.value=period
  ids.period.onchange()
  assert.equal(ids.phase.children.length,+period)
  ids.phase.value=phase
  ids.phase.onchange()
  assert.deepEqual(summary(),[rows[0][7],rows[1][7],rows[3][7]])
  assert.equal(ids.body.children.length,8)
  ids.body.children.forEach((tr,i)=>{
    assert.deepEqual(tr.children.slice(1).map(c=>Number(c.textContent)),rows.map(r=>r[i]))
  })
}
console.log('147 paired views and three presets passed in a mock DOM')
