const assert=require('node:assert/strict')
const html=require('node:fs').readFileSync('hybrid-grant.html','utf8')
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
ids.sample.value=ids.suite.value='0'
ids.width.value=ids.open.value=ids.pulse.value='1'
require('node:vm').runInNewContext(html.split('<script>')[1].split('</script>')[0],{
  document:{getElementById:id=>ids[id],createElement:()=>new Element()}
})
const value=(table,i,j)=>Number(ids[table].children[i].children[j].textContent.replaceAll(',',''))
assert.equal(value('example',1,4),0)
assert.equal(value('example',0,5),618)
assert.equal(value('example',1,5),610)
assert.match(ids.result.textContent,/1,725 more/)
ids.modulo.onclick()
assert.match(ids.result.textContent,/1,094 fewer/)
ids.uniform.onclick()
assert.equal(value('example',1,5),618)
ids.reset.onclick()
for(const [g,group] of data.groups.entries()){
  ids.suite.value=String(g)
  ids.suite.onchange()
  for(let i=0;i<64;i++){
    const x=i>>4,y=(i>>2)&3,z=i&3
    ids.width.value=String(1+x)
    ids.open.value=String(1+y)
    ids.pulse.value=String(1+z)
    ids.pulse.oninput()
    assert.equal(ids.bars.children.length,4)
    for(const [p,series] of group.series.entries()){
      assert.equal(value('totals',p,2),series[i][2])
      assert.equal(value('totals',p,4),series[i][4])
      const [label,track,amount]=ids.bars.children[p+1].children
      assert.equal(amount.textContent,series[i][0].toLocaleString('en-US'))
      assert(parseFloat(track.children[0].style.width)<=100)
    }
    for(const [j,rows] of data.cases.entries()){
      ids.sample.value=String(j)
      ids.sample.onchange()
      rows.forEach(([n,w,a,b,early,fixed],p)=>{
        const due=n+x*w+y*a+z*b
        assert.equal(value('example',p,3),due)
        assert.equal(value('example',p,5),due>512?fixed:early)
      })
    }
  }
}
console.log('Mock DOM passed for 256 price and workload settings, all replays and presets')
