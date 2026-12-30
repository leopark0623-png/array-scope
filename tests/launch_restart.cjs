// Validate UI controls and timing rows without a browser or a network.
const fs = require('node:fs')
const vm = require('node:vm')
const assert = require('node:assert/strict')
const html = fs.readFileSync('launch-restart.html', 'utf8')
class Element {
  children = []
  appendChild(c){ this.children.push(c) }
  replaceChildren(){ this.children=[] }
}
const nodes = Object.fromEntries([...html.matchAll(/id="([a-z]+)"/g)].map(m=>[m[1],new Element()]))
nodes.records.textContent = html.split('id="records">')[1].split('</script>')[0]
const records = JSON.parse(nodes.records.textContent)
nodes.read.value='10'
nodes.reply.value='00101'
nodes.slider.value='6'
vm.runInNewContext(html.split('<script>')[1].split('</script>')[0],{
  document:{getElementById:id=>nodes[id], createElement:()=>new Element()}
})
assert.equal(nodes.actual.textContent,'13 / 14')
let wrong=0
for(const {read,reply,reset,actual,baseline} of records){
  nodes.read.value=read
  nodes.read.oninput()
  nodes.reply.value=reply
  nodes.reply.oninput()
  assert.equal(Number(nodes.slider.max), baseline.indexOf('L'))
  nodes.slider.value=String(reset)
  nodes.slider.oninput()
  const shifted=baseline.slice(0,reset)+baseline
  const row=i=>nodes.trace.children[i].children.slice(1).map(c=>c.textContent).join('')
  assert.equal(row(3),actual)
  assert.equal(row(4),shifted)
  assert.equal(row(1),read.repeat(64).slice(0,row(1).length))
  assert.equal(row(2),reply.repeat(64).slice(0,row(2).length))
  const offer=actual.lastIndexOf('X')+1
  const first=actual.toUpperCase().indexOf('L',offer)
  assert.equal(nodes.actual.textContent,first+' / '+actual.indexOf('L'))
  assert.equal(nodes.naive.textContent,(reset+baseline.toUpperCase().indexOf('L'))+' / '+(reset+baseline.indexOf('L')))
  assert.equal(Number(nodes.commit.textContent),actual.length-1)
  wrong+=Number(nodes.actual.textContent!==nodes.naive.textContent)
}
assert.equal(records.length,40)
assert.equal(wrong,28)
nodes.restore.onclick()
assert.equal(nodes.naive.textContent,'11 / 12')
assert.equal(nodes.actual.textContent,'13 / 14')
console.log('Mock DOM matched all 40 schedules and restored the held request example')
