const assert=require('node:assert/strict')
const html=require('node:fs').readFileSync('bank-timing.html','utf8')
const nodes={},buttons=[]
for(const [,id] of html.matchAll(/ id="(\w+)"/g)){
  assert(!nodes[id])
  nodes[id]={}
}
nodes.bits.appendChild=b=>buttons.push(b)
nodes.clock.value=12
nodes.layout.value='stripe'
nodes.cases.textContent=html.split('id="cases" type="application/json">')[1].split('</script>')[0]
const data=JSON.parse(nodes.cases.textContent)
require('node:vm').runInNewContext(html.split('<script>')[1].split('</script>')[0],{
  document:{getElementById:id=>nodes[id],createElement:()=>({setAttribute(k,v){this[k]=v}})}
})
assert.equal(buttons.length,7)
for(const [name,clock,phrase] of [['miss',17,'14 clocks'],['hidden',14,'finish together'],['always',12,'4 clocks']]){
  nodes[name].onclick()
  assert.equal(+nodes.clock.value,clock)
  assert(nodes.lead.innerHTML.includes(phrase))
  nodes.next.onclick()
  assert.equal(+nodes.clock.value,clock+1)
  nodes.prev.onclick()
  assert.equal(+nodes.clock.value,clock)
}
let count=0
for(const layout of ['linear','stripe']){
  nodes.layout.value=layout
  nodes.layout.onchange()
  const [plans,rows]=data[layout]
  assert.equal(rows.length,127)
  for(let n=1;n<=127;n++){
    const bits=n.toString(2).padStart(7,'0')
    for(const bit of '10')buttons.forEach((b,i)=>{
      if(bits[i]===bit && b.textContent!==bit){
        assert(!b.disabled)
        b.onclick()
      }
    })
    if((n&(n-1))===0)buttons.find(b=>b.disabled).onclick()
    assert.equal(buttons.map(b=>b.textContent).join(''),bits)
    const runs=rows[n-1],span=Math.max(...runs.map(x=>x[2]))
    const gap=runs[1][2]-runs[2][2]
    assert(nodes.lead.innerHTML.includes(gap?('saves '+gap+' clock'):'finish together'))
    assert.equal(+nodes.clock.max,span-1)
    for(let t=0;t<span;t++){
      nodes.clock.value=String(t)
      nodes.clock.oninput()
      assert.equal(nodes.time.textContent,'Clock '+t+' · READY '+bits[t%7])
      assert.equal(nodes.prev.disabled,t===0)
      assert.equal(nodes.next.disabled,t===span-1)
      const lanes=nodes.tracks.innerHTML.split('<div class="lane">').slice(1)
      assert.equal(lanes.length,3)
      lanes.forEach((lane,k)=>{
        const [start,offers,total]=runs[k]
        assert(lane.includes(total+' clocks through commit'))
        const bars=[...lane.matchAll(/<i class="(.)" data-focus="(.)"/g)]
        assert.equal(bars.length,span)
        assert.deepEqual(bars.flatMap((x,j)=>x[2]==='1'?[j]:[]),[t])
        assert.deepEqual(bars.flatMap((x,j)=>x[1]==='A'?[j]:[]),offers.map(x=>x[1]))
        assert.equal(bars[total-1][1],'K')
        const i=t<=offers[0][1]?0:1
        const [offer,fire]=offers[i]
        const j=t-(i===0?start:offers[0][1]+1)
        const issue=plans[k][i][j]?.[0]||[]
        const ret=k===0?issue:(plans[k][i][j-1]?.[0]||[])
        const fmt=a=>a.join(', ')||'–'
        assert(lane.includes('Issue '+fmt(issue)+' · Return '+fmt(ret)+' · '))
        if(t>=offer && t<=fire)assert.equal(bars[t][1],t===fire?'A':'H')
        if(t>=start && t<offer)assert.equal(bars[t][1],issue.length?(ret.length?'B':'I'):'R')
      })
      count++
    }
  }
}
console.log(count,'clock positions across 254 selections and all three schedules')
