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
ids.captures.textContent=html.split('id="captures" type="application/json">')[1].split('</script>')[0]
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
const readerRow=i=>ids.handoff.children[i].children.slice(1).map(c=>Number(c.textContent))
assert.deepEqual(readerRow(5),[362,367,362])
assert.match(ids.conflict.textContent,/store wins at 344/)
ids.eager.onclick()
assert.deepEqual(readerRow(5),[362,354,354])
const snapshots=JSON.parse(ids.captures.textContent)
let index=0
for(let n=1;n<=32;n++){
  ids.interval.value=String(n)
  ids.interval.onchange()
  assert.equal(ids.offset.children.length,n)
  for(let p=0;p<n;p++){
    ids.offset.value=String(p)
    ids.offset.onchange()
    const rows=snapshots[index++]
    for(let j=0;j<6;j++) assert.deepEqual(readerRow(j),rows.map(r=>r[j]))
    assert.deepEqual([ids.refEnd,ids.oldEnd,ids.newEnd].map(e=>+e.textContent),readerRow(5))
    for(const row of rows){
      assert.equal(row[2]%n,p)
      assert.equal(row[5],Math.max(row[3],row[4]))
    }
  }
}
assert.equal(index,snapshots.length)
ids.clash.onclick()
assert.deepEqual(readerRow(3),[344,367,344])
console.log('528 reader phases and two presets passed in a mock DOM')
