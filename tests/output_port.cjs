const assert=require('node:assert/strict')
const html=require('node:fs').readFileSync('output-port.html','utf8')
class Element {
  constructor(){this.children=[];this.style={}}
  appendChild(e){this.children.push(e)}
  replaceChildren(){this.children=[]}
}
const n={}
for(const [,id] of html.matchAll(/ id="(\w+)"/g)){
  assert(!n[id])
  n[id]=new Element()
}
n.case.selectedIndex=0
n.data.textContent=html.split('id="data" type="application/json">')[1].split('</script>')[0]
const traces=JSON.parse(n.data.textContent)
assert.equal(traces.length,html.match(/<option>/g).length)
require('node:vm').runInNewContext(html.split('<script>')[1].split('</script>')[0],{
  document:{getElementById:id=>n[id],createElement:()=>new Element()}
})
let checks=0
const status=i=>n.rows.children[i].children[2].textContent
for(const [i,{start,runs}] of traces.entries()){
  n.case.selectedIndex=i
  n.case.onchange()
  const t=[59,76,76][i]
  assert.equal(n.tick.textContent,t)
  assert.match(status(1),/Write wins/)
  assert.match(status(2),i===2?/Write wins/:/Read wins/)
  assert.equal(n.jump.disabled,i===2)
  if(i!==2){
    n.jump.onclick()
    assert.equal(n.tick.textContent,[55,75][i])
    n.jump.onclick()
    assert.equal(n.tick.textContent,t)
  }
  n.prev.onclick()
  assert.equal(n.tick.textContent,t-1)
  n.next.onclick()
  assert.equal(n.tick.textContent,t)
  const end=[90,90,88][i]
  assert.equal(n.clock.min,start)
  assert.equal(n.clock.max,end)
  for(let clock=start;clock<=end;clock++){
    n.clock.value=String(clock)
    n.clock.oninput()
    assert.equal(n.prev.disabled,clock===start)
    assert.equal(n.next.disabled,clock===end)
    assert.equal(n.rows.children.length,3)
    runs.forEach(({clocks,times},k)=>{
      const [line,lane]=n.rows.children[k].children
      assert(line.children[1].textContent.endsWith('Finish '+times[4]))
      const cell=lane.children[clock-start]
      assert(cell.className.endsWith(' pick'))
      const e=clocks[clock-start]
      if(!e) assert.equal(status(k),'Finished')
      else{
        const code=e[0]==='read'?(e[2]==='write'?'B':'R'):e[2]==='write'?'W':e[4]==='bank_wait'?'A':''
        assert.equal(cell.textContent,code)
        if(e[1]!==null)assert(status(k).includes('word '+e[1]))
      }
    })
    checks++
  }
}
assert.match(status(1),/Read word 22/)
console.log(checks,'clock positions checked across three policies in a mock DOM')
