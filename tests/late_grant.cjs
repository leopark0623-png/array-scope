const assert=require('node:assert/strict')
const html=require('node:fs').readFileSync('late-grant.html','utf8')
class Element {
  constructor(){this.children=[];this.style={setProperty(k,v){this[k]=v}}}
  replaceChildren(){this.children=[]}
  append(...nodes){this.children.push(...nodes)}
}
const ids={}
for(const [,id] of html.matchAll(/ id="(\w+)"/g)){
  assert(!ids[id])
  ids[id]=new Element()
}
ids.dataset.textContent=html.split('id="dataset" type="application/json">')[1].split('</script>')[0]
const data=JSON.parse(ids.dataset.textContent)
ids.price.value='2'
ids.budget.value='512'
ids.group.value='0'
require('node:vm').runInNewContext(html.split('<script>')[1].split('</script>')[0],{
  document:{getElementById:id=>ids[id],createElement:()=>new Element()}
})
const cell=(table,i,j)=>ids[table].children[i].children[j].textContent
assert.equal(cell('tables',0,1),'Store')
assert.equal(cell('tables',1,1),'Input')
assert.match(ids.outcome.textContent,/48 clocks/)
assert.equal(cell('summary',2,1),'41,794')
assert.equal(cell('prices',0,3),'-3,003')
for(let i=1;i<=4;i++){
  ids.price.value=String(i)
  ids.price.oninput()
  data.prices.forEach((r,j)=>assert.equal(cell('prices',j,2),r[i-1].toLocaleString('en-US')))
}
for(const [space,rows] of Object.entries(data.example)){
  ids.capacity.value=space
  ids.capacity.onchange()
  for(let n=240;n<=600;n++){
    ids.budget.value=String(n)
    ids.budget.oninput()
    assert.equal(ids.lanes.children.length,3)
    rows.forEach(([work,end,built,assigned,size],i)=>{
      assert.equal(cell('tables',i,3),String(size))
      const lane=ids.lanes.children[i]
      assert.equal(lane.children[2].textContent,(n===512?end:n>=work?431:479)+' clocks')
      assert.equal(lane.children[1].children[0].className,n>=work?'bar':'bar miss')
    })
  }
}
for(const [i,g] of data.groups.entries()){
  ids.group.value=String(i)
  ids.group.onchange()
  assert.equal(ids.space.value,'57')
  assert.equal(ids.space.children.length,g.spaces.length)
  g.spaces.forEach((space,j)=>{
    ids.space.value=String(space)
    ids.space.onchange()
    g.rows.slice(3*j,3*j+3).forEach((r,p)=>{
      assert.equal(cell('summary',p,1),r[0].toLocaleString('en-US'))
      assert.equal(cell('traffic',p,2),r[4].toLocaleString('en-US'))
      assert.equal(cell('summary',p,5),p?String(r[9]):'—')
    })
  })
}
console.log('Mock DOM passed for 2,527 replay settings and 11 workload/capacity combinations')
