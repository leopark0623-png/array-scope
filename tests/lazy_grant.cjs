const assert=require('node:assert/strict')
const html=require('node:fs').readFileSync('lazy-grant.html','utf8')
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
ids.cap.value=512
require('node:vm').runInNewContext(html.split('<script>')[1].split('</script>')[0],{
  document:{getElementById:id=>ids[id],createElement:()=>new Element()}
})
const series=id=>ids[id].children.filter(x=>x.className==='metric')
  .map(line=>Number(line.children[1].textContent.replaceAll(',','')))
const cell=(row,col)=>ids.body.children[row].children[col].textContent
assert.deepEqual(series('cost'),[2738640,2241582,6655560,2500160])
assert.deepEqual(series('gain'),[30497,28564,36277,26017])
assert.equal(cell(3,3),'2,242')
assert.equal(cell(1,4),'2,469')
ids.late.onclick()
assert.deepEqual(series('gain'),[19299,18039,22325,16179])
ids.full.onclick()
assert.deepEqual(series('cost'),[2281833,1814628,6191127,2303912])
assert.deepEqual(series('gain'),Array(4).fill(26974))
ids.before.onclick()
assert.equal(series('gain')[3],44004)
assert.match(ids.edge.textContent,/570/)
ids.after.onclick()
assert.equal(series('gain')[3],44012)
assert.match(ids.edge.textContent,/562/)
ids.zero.onclick()
assert.deepEqual(series('cost'),[666540,0,4887900,0])
assert.deepEqual(series('gain'),[0,0,0,0])
ids.usual.onclick()
assert.match(ids.delta.textContent,/10,260 fewer clocks/)
ids.now.onclick()
ids.cap.value=3604
ids.cap.oninput()
assert.deepEqual(series('cost'),[3269669,2837439,6962439,3398264])
assert.deepEqual(series('gain'),Array(4).fill(44012))
for(let i=0;i<4;i++)assert.equal(cell(i,3),'0')
console.log('First-use controls and 1,346/1,347 boundary passed in a mock DOM')
