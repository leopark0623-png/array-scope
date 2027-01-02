const assert=require('node:assert/strict')
const html=require('node:fs').readFileSync('staged-grant.html','utf8')
class Element {
  constructor(){this.children=[];this.style={}}
  setAttribute(k,v){this[k]=v}
  append(child){this.children.push(child)}
  replaceChildren(){this.children=[]}
}
const ids={}
for(const [,id] of html.matchAll(/ id="(\w+)"/g)){
  assert(!ids[id])
  ids[id]=new Element()
}
ids.dataset.textContent=html.split('id="dataset" type="application/json">')[1].split('</script>')[0]
ids.ahead.value=16
ids.cap.value=512
ids.mask.value='10001'
ids.clock.value=7
require('node:vm').runInNewContext(html.split('<script>')[1].split('</script>')[0],{
  document:{getElementById:id=>ids[id],createElement:()=>new Element()}
})
const series=id=>ids[id].children.filter(x=>x.className==='metric')
  .map(line=>Number(line.children[1].textContent.replaceAll(',','')))
const column=i=>ids.replay.children.map(r=>Number(r.children[i].textContent))
assert.deepEqual(series('cost'),[2452553,2243524,2103059])
assert.deepEqual(series('gain'),[29504,36779,40005])
assert.deepEqual(column(3),[419,378,378])
ids.late.onclick()
assert.deepEqual(series('gain'),[18668,22958,24589])
assert.deepEqual(column(3),[])
ids.cold.onclick()
assert.deepEqual(series('cost'),[1534657,1409867,1333044])
ids.now.onclick()
assert.deepEqual(series('gain'),[28564,35316,39581])
ids.full.onclick()
assert.deepEqual(series('gain'),[44012,44012,44012])
ids.loss.onclick()
assert.deepEqual(column(1),[741,495,521])
assert.deepEqual(column(3),[578,570,578])
ids.cap.value=521
ids.cap.oninput()
assert.deepEqual(column(3),[578,570,570])
ids.win.onclick()
ids.ahead.value=64
ids.ahead.oninput()
assert.deepEqual(column(1),[522,466,352])
assert.deepEqual(series('gain'),[30497,38339,40341])
ids.cap.value=0
ids.cap.oninput()
assert.deepEqual(series('cost'),[666540,666540,666540])
ids.reset.onclick()
for(const mask of ['10001','11000','0100011','10000']){
  ids.mask.value=mask
  ids.mask.onchange()
  for(let t=0;t<=31;++t){
    ids.clock.value=t
    ids.clock.oninput()
    let u=t
    while(mask[u%mask.length]!=='1')++u
    assert.equal(ids.next.textContent.split('grant at ')[1],String(u))
  }
}
console.log('Split budgets, both counterexamples and 128 phase selections passed in a mock DOM')
