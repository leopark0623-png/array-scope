const assert=require('node:assert/strict')
const html=require('node:fs').readFileSync('pulse-phase.html','utf8')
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
ids.suite.value=ids.direction.value='0'
ids.bits.value='8'
ids.period.value='7'
ids.phase.value='2'
ids.starts.value='1, 2, 3'
require('node:vm').runInNewContext(html.split('<script>')[1].split('</script>')[0],{
  document:{getElementById:id=>ids[id],createElement:()=>new Element()}
})
assert.equal(ids.warm.textContent,'40,205')
ids.loss.onclick()
assert.match(ids.detail.textContent,/512 units and finishes at 442.*516 and finishes at 458/)
for(const [i,g] of data.entries()){
  ids.suite.value=String(i)
  ids.suite.onchange()
  for(let j=0;j<4;j++){
    ids.bits.value=String(2**j)
    ids.bits.onchange()
    assert.equal(ids.rows.children.length,2)
    assert.equal(ids.cold.textContent,g.stats[j][0][0].toLocaleString('en-US'))
    assert.equal(ids.warm.textContent,g.stats[j][1][0].toLocaleString('en-US'))
    for(let k=0;k<2;k++){
      ids.direction.value=String(k)
      ids.direction.onchange()
      const c=g.cases[j][k]
      assert(ids.detail.textContent.includes(c?c[0]+' clocks':'No pair'))
    }
  }
}
ids.mask.onclick()
assert(ids.trace.children.every(r=>r.children[2].textContent==='Mask'))
ids.jump.onclick()
assert.equal(ids.trace.children[5].children[2].textContent,'Fold')
let checked=0
for(let w=2;w<=64;w++)for(let f=0;f<w;f++){
  const starts=[0,f,f+1,f+w,f,f+2*w,f+w+1,2147483584,0]
  ids.period.value=String(w)
  ids.phase.value=String(f)
  ids.starts.value=starts.join(',')
  ids.run.onclick()
  assert.equal(ids.trace.children.length,starts.length)
  ids.trace.children.forEach((r,i)=>{
    const t=starts[i],end=t+(f+w-t%w)%w
    assert.equal(r.children[3].textContent,end.toLocaleString('en-US'))
    checked++
  })
}
for(const s of ['','-1','0,,1','2147483585','1.5','1,'.repeat(32)+'2']){
  ids.starts.value=s
  ids.run.onclick()
  assert.equal(ids.trace.children.length,0)
}
console.log('Mock DOM passed for 40 comparisons and '+checked+' pulse answers')
