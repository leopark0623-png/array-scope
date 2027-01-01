// Event-handler checks for the offline page, without a layout engine.
const assert=require('node:assert/strict')
const html=require('node:fs').readFileSync('batch-recovery.html','utf8')
class Element {
  constructor(){this.children=[]}
  setAttribute(name,value){this[name]=value}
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
const launchRow=i=>ids.launch.children[i].children.slice(1).map(c=>Number(c.textContent))
assert.deepEqual(launchRow(6),[642,658,642])
ids.bursts.onclick()
assert.deepEqual(launchRow(0),[242,238,239])
assert.deepEqual(launchRow(6),[418,426,418])
assert.match(ids.explain.textContent,/274, before B1 is eligible at 315/)
assert.equal(ids.bursts['aria-pressed'],'true')
ids.sparse.onclick()
assert.deepEqual(launchRow(1),[330,325,330])
assert.deepEqual(launchRow(6),[642,658,642])
assert.match(ids.explain.textContent,/338, before B1 is eligible at 460/)
assert.equal(ids.bursts['aria-pressed'],'false')
console.log('Two matrix launches passed in a mock DOM')
