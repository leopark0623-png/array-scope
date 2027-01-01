const assert = require('node:assert/strict')
const html = require('node:fs').readFileSync('phase-risk.html','utf8')
class Element {
  constructor() {
    this.selectedIndex=0
    this.children=[]
    this.style={setProperty(){}}
  }
  get value(){return this.children[this.selectedIndex].value}
  replaceChildren(){this.children=[]}
  appendChild(item){this.children.push(item)}
  add(item){this.appendChild(item)}
  insertRow(){const row=new Element();this.appendChild(row);return row}
  insertCell(){return this.insertRow()}
  setAttribute(key,value){this[key]=value}
}
const nodes={}
for(const [,id] of html.matchAll(/ id="(\w+)"/g)){
  assert(!nodes[id])
  nodes[id]=new Element()
}
nodes.runs.textContent=html.split('id="runs" type="application/json">')[1].split('</script>')[0]
const data=JSON.parse(nodes.runs.textContent)
assert.equal(data.length,html.match(/<option>/g).length)
require('node:vm').runInNewContext(html.split('<script>')[1].split('</script>')[0],{
  document:{getElementById:id=>nodes[id],createElement:()=>new Element()},
  Option:class {constructor(text,value){this.value=value}}
})
assert.equal(nodes.nom.textContent,'91 clocks')
assert.equal(nodes.risk.textContent,'101 clocks')
assert.equal(nodes.bestNote.textContent,'Shift +10')
let checks=0,clicks=0
for(const [index,d] of data.entries()){
  nodes.case.selectedIndex=index
  nodes.case.onchange()
  assert.equal(nodes.phase.children.length,d.grid[0].length)
  assert.equal(nodes.cap.children.length,new Set(d.bounds).size)
  for(let i=0;i<nodes.cap.children.length;i++){
    nodes.cap.selectedIndex=i
    nodes.cap.onchange()
    const cap=Number(nodes.cap.value)
    for(let t=0;t<d.grid[0].length;t++){
      nodes.phase.selectedIndex=t
      nodes.phase.onchange()
      const costs=d.grid.map((row,s)=>({s,nom:row[t],peak:Math.max(...row)}))
        .filter(x=>d.bounds[x.s]<=cap)
      costs.sort((x,y)=>x.nom-y.nom || x.s-y.s)
      assert.equal(nodes.nom.textContent,costs[0].nom+' clocks')
      assert.equal(nodes.risk.textContent,costs[0].peak+' clocks')
      costs.sort((x,y)=>x.peak-y.peak || x.s-y.s)
      const best=costs.filter(x=>x.peak===costs[0].peak).map(x=>'+'+x.s)
      assert.equal(nodes.bestNote.textContent,'Shift '+best.join(', '))
      assert.equal(nodes.best.textContent,costs[0].peak+' clocks')
      checks++
      for(const [s,row] of d.grid.entries()){
        const line=nodes.map.children[s+1]
        assert.equal(line.className==='out',d.bounds[s]>cap)
        assert.equal(line.className==='win',best.includes('+'+s))
        const cell=line.children[t+2].children[0]
        cell.onclick()
        assert.equal(cell['aria-pressed'],'true')
        let wait=0
        while(d.read[(t+wait)%d.read.length]==='0') wait++
        assert(nodes.detail.textContent.includes('· '+wait+' clocks before the first grant + '+(row[t]-wait)+' clocks from grant through commit = '+row[t]+' clocks.'))
        clicks++
      }
    }
  }
}
console.log(checks+' launch and cap settings, '+clicks+' cell selections checked')
