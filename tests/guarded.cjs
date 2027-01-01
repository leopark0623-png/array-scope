const assert=require('node:assert/strict')
const html=require('node:fs').readFileSync('guarded.html','utf8')
const nodes={}
for(const [,id] of html.matchAll(/ id="(\w+)"/g)){
  assert(!nodes[id])
  nodes[id]={selectedIndex:0}
}
nodes.data.textContent=html.split('id="data" type="application/json">')[1].split('</script>')[0]
const cases=JSON.parse(nodes.data.textContent)
require('node:vm').runInNewContext(html.split('<script>')[1].split('</script>')[0],{
  document:{getElementById:id=>nodes[id]}
})
assert.equal(nodes.slider.value,83)
assert(nodes.detail.innerHTML.includes('denied B3+0'))
nodes.jump.onclick()
assert.equal(nodes.slider.value,90)
let checked=0
for(const [i,[read,write,runs]] of cases.entries()){
  nodes.case.selectedIndex=i>>1
  nodes.bus.selectedIndex=i%2
  nodes.bus.onchange()
  assert(nodes.masks.textContent.includes(read) && nodes.masks.textContent.includes(write))
  assert.deepEqual([...nodes.summary.innerHTML.matchAll(/<b>(\d+)<\/b>/g)].map(m=>Number(m[1])),runs.map(r=>r.length))
  const end=Math.max(...runs.map(r=>r.length))-1
  const lost=[]
  for(let t=0;t<=end;t++){
    nodes.slider.value=String(t)
    nodes.slider.oninput()
    assert.equal(nodes.clock.textContent,'Clock '+t)
    const tags=[...nodes.tracks.innerHTML.matchAll(/<i class="[^"]* now">([^<]*)<\/i>/g)]
    assert.equal(tags.length,3)
    const rows=nodes.detail.innerHTML.split('<tr>').slice(1)
    for(const [p,r] of runs.entries()){
      const e=r[t]
      if(!e){
        assert(rows[p].includes('Done'))
        assert.equal(tags[p][1],'')
        continue
      }
      const [,phase,a,b,x,y]=e
      const readOK=/^read /.test(a),writeOK=/^write /.test(b)
      const denied=/^denied /.test(a)
      if(denied){
        assert(writeOK && i%2===0)
        lost.push(t)
      }
      assert.equal(tags[p][1],denied?'X':[['–','W'],['R','B']][+readOK][+writeOK])
      assert.deepEqual([...rows[p].matchAll(/<td>([^<]+)<\/td>/g)].map(m=>m[1]),[phase,a||'–',b||'–',x+' / '+y])
    }
    checked++
  }
  nodes.next.onclick()
  assert.equal(nodes.slider.value,end)
  nodes.slider.value='0'
  nodes.back.onclick()
  assert.equal(nodes.slider.value,0)
  assert.equal(nodes.jump.disabled,!lost.length)
  for(const t of new Set(lost)){
    nodes.jump.onclick()
    assert.equal(nodes.slider.value,t)
  }
  if(lost.length){
    nodes.jump.onclick()
    assert.equal(nodes.slider.value,lost[0])
  }
}
console.log(cases.length,'cases,',checked,'clock positions and denial navigation verified')
