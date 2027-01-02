const assert=require('node:assert/strict')
const html=require('node:fs').readFileSync('clocked-pair.html','utf8')
class Element {
  constructor(){this.children=[];this.style={}}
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
require('node:vm').runInNewContext(html.split('<script>')[1].split('</script>')[0],{
  document:{getElementById:id=>ids[id],createElement:()=>new Element()}
})
assert.equal(ids.finish.textContent,'436')
assert.equal(ids.need.textContent,'533')
let checks=0, held=0
for(const [i,[gain,pause,key,times,before,after]] of data.cases.entries()){
  ids.sample.value=String(i)
  ids.sample.onchange()
  assert.equal(ids.mode.value,String(i))
  for(let j=0;j<3;j++){
    ids.mode.value=String(j)
    ids.mode.onchange()
    const need=times[j+1]
    assert.equal(ids.need.textContent,String(need))
    assert.equal(ids.summary.children[j+1].className,'active')
    ids.short.onclick()
    assert.equal(ids.finish.textContent,String(before))
    ids.fit.onclick()
    assert.equal(ids.finish.textContent,String(after))
    for(let b=0;b<=576;b++){
      ids.slider.value=String(b)
      ids.slider.oninput()
      const q=data.records[i][j].find(x=>x[6]>b)
      const active=ids.rows.children.filter(x=>x.className==='active')
      assert.equal(ids.finish.textContent,String(b<need?before:after))
      assert.equal(active.length,Number(Boolean(q)))
      if(q){
        const cells=active[0].children.map(x=>x.textContent)
        assert.equal(cells[3],b>q[0]?String(q[0]):'—')
        assert.equal(cells[4],b>q[5]?String(q[5]):'—')
        assert.equal(cells[6],'—')
        if(b>q[5]){
          assert.equal(cells[7],'Held, cancelled')
          held++
        }
      }
      checks++
    }
    ids.reset.onclick()
    assert.equal(ids.budget.textContent,'512')
  }
}
assert(held>0)
console.log('Mock DOM passed for '+checks+' budgets including '+held+' held replies')
