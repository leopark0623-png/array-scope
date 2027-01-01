const assert=require('node:assert/strict')
const html=require('node:fs').readFileSync('pack-ahead.html','utf8')
const nodes={},cells=[]
for(const [,id] of html.matchAll(/ id="(\w+)"/g)){
  assert(!nodes[id])
  nodes[id]={style:{},setAttribute(k,v){this[k]=v}}
}
nodes.map.appendChild=node=>{if(node.type==='button')cells.push(node)}
nodes.cases.textContent=html.split('id="cases" type="application/json">')[1].split('</script>')[0]
nodes.bus.value='priority'
const data=JSON.parse(nodes.cases.textContent)
require('node:vm').runInNewContext(html.split('<script>')[1].split('</script>')[0],{
  document:{getElementById:id=>nodes[id],createElement:type=>({type,setAttribute(k,v){this[k]=v}})}
})
assert.equal(cells.length,217)
for(const [name,phrase] of [['gain','77 → 72'],['same','73 → 73'],['miss','73 → 77']]){
  nodes[name].onclick()
  assert(nodes.headline.innerHTML.includes(phrase))
}
assert(nodes.headline.innerHTML.includes('Input blocked at 55. Last input at 62.'))
for(const policy of ['priority','parallel']){
  nodes.bus.value=policy
  nodes.bus.onchange()
  assert.equal(nodes.summary.textContent,policy==='priority'?'63 faster · 133 tied · 21 slower':'77 faster · 140 tied · 0 slower')
  cells.forEach((b,i)=>{
    b.onclick()
    assert.equal(cells.filter(c=>c['aria-pressed']==='true').length,1)
    assert.equal(b['aria-pressed'],'true')
    const [a,c]=data[policy][i]
    assert.equal(Number(b.textContent),a[0]-c[0])
    assert(nodes.headline.innerHTML.includes(a[0]+' → '+c[0]))
    assert.equal(nodes.settings.textContent,'Input phase '+Math.floor(i/31)+' · Write mask '+(i%31+1).toString(2).padStart(5,'0'))
    const lo=Math.min(a[2][0],c[2][0],a[1].at(-1),c[1].at(-1))-2
    const tracks=nodes.axis.innerHTML.split('<strong>').slice(2)
    assert.equal(tracks.length,4)
    for(const [k,r] of [a,c].entries()){
      assert(nodes.times.innerHTML.includes('<td>'+r[1].at(-1)+'</td><td>'+r[2].join(', ')+'</td><td>'+r[0]+'</td>'))
      for(const [code,channel] of [['A',1],['C',2],['X',3]]){
        const lane=tracks[2*k+Number(code==='C')]
        const tags=[...lane.matchAll(/<i class="(\w*)" title="Clock (\d+)">([ACX]?)<\/i>/g)]
        assert.equal(tags.length,Math.max(a[0],c[0])-lo)
        assert.deepEqual(tags.filter(m=>m[3]===code).map(m=>Number(m[2])),r[channel].filter(t=>t>=lo))
      }
    }
  })
}
console.log('434 selections verified, including grant and contention clocks')
