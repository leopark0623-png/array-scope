const assert=require('node:assert/strict')
const html=require('node:fs').readFileSync('grant-pool.html','utf8')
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
ids.order.value=2
ids.limit.value=57
require('node:vm').runInNewContext(html.split('<script>')[1].split('</script>')[0],{
  document:{getElementById:id=>ids[id],createElement:()=>new Element(),createElementNS:()=>new Element()}
})
const val=(i,j)=>Number(ids.body.children[i].children[j].textContent.replaceAll(',',''))
assert.equal(val(3,4),40165)
assert.equal(val(3,1),20.39)
ids.before.onclick()
assert.equal(val(2,4),38735)
ids.after.onclick()
assert.equal(val(2,4),38435)
assert.match(ids.delta.textContent,/\+488 clocks/)
ids.order.value=1
ids.order.onchange()
assert.equal(ids.label.textContent,'Store first')
ids.other.onclick()
ids.before.onclick()
assert.equal(val(3,4),768)
ids.after.onclick()
assert.equal(val(3,4),736)
ids.max.onclick()
assert.equal(val(3,4),881)
ids.zero.onclick()
assert.equal(val(3,4),480)
for(const group of ['main','other']){
  ids[group].onclick()
  for(let n=0;n<=192;n++){
    ids.limit.value=n
    ids.limit.oninput()
    for(let i=0;i<5;i++){
      assert(val(i,1)<=n && val(i,2)>=val(4,2) && val(i,4)<=val(4,4))
    }
    const lines=ids.chart.children.filter(item=>item.points)
    assert.equal(lines.length,3)
    for(const line of lines){
      assert.equal(line.points.split(' ').length,193)
      assert(!/NaN|Infinity/.test(line.points))
    }
  }
}
ids.target.onclick()
assert.equal(val(3,4),897)
ids.tight.onclick()
const ends=()=>ids.slots.children.map(x=>x.children[2].textContent.slice(-3))
assert.deepEqual(ends(),['570','570'])
ids.loose.onclick()
assert.deepEqual(ends(),['578','570'])
for(const [i,finish] of [431,479,479,479,431].entries()){
  ids.cases.children[i].onclick()
  assert.equal(ids.outcome.textContent.slice(-3),String(finish))
}
console.log('386 workload and capacity combinations, comparison controls and both replay outcomes passed in a mock DOM')
