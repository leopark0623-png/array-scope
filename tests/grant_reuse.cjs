const assert=require('node:assert/strict')
const html=require('node:fs').readFileSync('grant-reuse.html','utf8')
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
ids.reps.value=3
require('node:vm').runInNewContext(html.split('<script>')[1].split('</script>')[0],{
  document:{getElementById:id=>ids[id],createElement:()=>new Element()}
})
const totals=()=>ids.body.children.map(row=>row.children[3].textContent)
assert.deepEqual(totals(),['6,046,437','3,269,669','6,962,439','4,850,439'])
assert.match(ids.share.textContent,/^2,052 /)
assert.equal(ids.total.textContent,'1,182')
ids.two.onclick()
assert.match(ids.detail.textContent,/8 more/)
ids.three.onclick()
assert.match(ids.detail.textContent,/12 fewer/)
ids.grouped.onclick()
assert.equal(totals()[3],'3,479,694')
ids.shuffled.onclick()
assert.equal(totals()[3],'7,137,978')
let count=0
for(const delay of ['late','now']){
  ids[delay].onclick()
  for(const [j,item] of ids.sample.children.entries()){
    ids.sample.value=j
    ids.sample.onchange()
    const t=+item.textContent||601
    for(const n of [t-1,t]){
      if(n>600)continue
      ids.reps.value=n
      ids.reps.oninput()
      assert.equal(ids.detail.textContent.includes('fewer'),n===t)
    }
    count++
  }
  ids.one.onclick()
  assert.match(ids.share.textContent,/^0 /)
  ids.many.onclick()
  assert.equal(ids.share.textContent.split(' ')[0],delay==='late'?'2,523':'4,028')
}
ids.original.onclick()
ids.late.onclick()
assert.equal(totals()[3],'4,079,127')
assert.equal(count,177)
console.log('Checked both delays, all arrival orders and 177 crossover examples in a mock DOM')
