const assert=require('node:assert/strict')
const html=require('node:fs').readFileSync('commit-risk.html','utf8')
class Element {
  constructor(){this.children=[]}
  appendChild(e){this.children.push(e)}
  replaceChildren(){this.children=[]}
  insertRow(){const row=new Element();this.appendChild(row);return row}
  insertCell(){return this.insertRow()}
  setAttribute(name,value){this[name]=value}
}
const n={}
for(const [,id] of html.matchAll(/ id="(\w+)"/g)){
  assert(!n[id])
  n[id]=new Element()
}
n.data.textContent=html.split('id="data" type="application/json">')[1].split('</script>')[0]
const {runs,grid,mask}=JSON.parse(n.data.textContent)
assert.equal(runs.length,html.match(/<option/g).length)
n.pick.selectedIndex=1
n.limit.value=101
require('node:vm').runInNewContext(html.split('<script>')[1].split('</script>')[0],{
  document:{getElementById:id=>n[id],createElement:()=>new Element()}
})
assert.equal(n.pending.textContent,'56')
assert.equal(n.visible.textContent,'None')
assert.equal(n.clock.textContent,'95')
n.next.onclick()
assert.equal(n.clock.textContent,'96')
n.back.onclick()
assert.equal(n.clock.textContent,'95')
let clicks=0
for(const [i,r] of runs.entries()){
  n.pick.selectedIndex=i
  n.pick.onchange()
  assert.equal(n.edge.disabled,r.rows.at(-1)[0]<102)
  for(const [k,[t,phase,panel,valid,ready,bytes,visible]] of r.rows.entries()){
    n.ticks.children[k].onclick()
    assert.equal(n.ticks.children[k]['aria-pressed'],'true')
    assert.equal(n.clock.textContent,String(t))
    assert.equal(n.pending.textContent,String(bytes))
    assert.equal(n.pins.textContent,panel==='K'?valid+' / '+ready:'—')
    assert.equal(n.visible.textContent,['None','Matrix','−16256'][visible+1])
    assert.equal(n.next.disabled,k===r.rows.length-1)
    assert.equal(n.back.disabled,k===0)
    clicks++
  }
  n.cursor.value='0'
  n.cursor.oninput()
  assert.equal(n.clock.textContent,'93')
  if(!n.edge.disabled){
    n.edge.onclick()
    assert.equal(n.clock.textContent,'102')
    if(r.reset===102) assert.match(n.story.textContent,/discards 56/)
    else assert.equal(n.visible.textContent,'Matrix')
  }
  n.last.onclick()
  assert.equal(n.visible.textContent,r.reset===102?'−16256':'Matrix')
}
const lag=Array.from(mask,(_,i)=> (mask+mask).indexOf('1',i)-i)
for(let d=90;d<=107;d++){
  n.limit.value=d
  n.limit.oninput()
  grid.forEach((row,s)=>{
    const costs=row.concat(row).map((x,t)=>x+lag[(t+x-1)%8])
    const peak=Math.max(...costs)
    const cells=n.body.children[s].children
    assert.deepEqual(cells.map(c=>c.textContent),['+'+s,Math.max(...costs.slice(0,12)),peak,
      costs.indexOf(peak),costs.filter(x=>x>d).length])
    if(s===11) assert.equal(cells[2].className,'good')
  })
}
console.log(clicks+' trace positions and 216 deadline rows checked')
