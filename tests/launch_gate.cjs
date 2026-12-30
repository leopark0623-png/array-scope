// Exercise the offline page in a minimal DOM and cross-check both output rows.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const vm = require('node:vm')
const {execFileSync} = require('node:child_process')
const page = fs.readFileSync('launch-gate.html','utf8')
class Element {
  children = []
  attributes = {}
  appendChild(node){ this.children.push(node) }
  setAttribute(key,value){ this.attributes[key]=value }
}
const nodes = Object.fromEntries([...page.matchAll(/id="([a-z]+)"/g)].map(m=>[m[1],new Element()]))
nodes.edges.textContent = page.split('id="edges">')[1].split('</script>')[0]
vm.runInNewContext(page.split('<script>')[1].split('</script>')[0],{
  document:{getElementById:id=>nodes[id], createElement:()=>new Element()}
})
const paths = []
function capture(){
  const path = nodes.command.textContent.split(' ').pop()
  assert.match(path,/^[0-7]{10}$/)
  for (const [j,key] of ['reset','read','response'].entries()){
    nodes[key].children.forEach((cell,i)=>{
      const button=cell.children[0]
      const high=Boolean(Number(path[i]) & (4>>j))
      assert.equal(button.attributes['aria-pressed'], String(high))
      assert.equal(button.textContent,high?'1':'0')
    })
  }
  const row = key=>nodes[key].children.map(c=>c.textContent)
  paths.push([path,row('good'),row('stale')])
}
assert.match(nodes.summary.textContent,/edge 3 .* 9 \/ 7$/)
for(const id of ['fault','clean','twice','fast']){
  nodes[id].onclick()
  capture()
  for(const key of ['reset','read','response']){
    for(const cell of nodes[key].children){
      const button=cell.children[0]
      button.onclick()
      capture()
      button.onclick()
    }
  }
}
assert.match(nodes.summary.textContent,/No mismatch .* 2 \/ 2$/)
const script = `
from examples.launch_gate import DEMO, replay, missed_restart, graphs
import json, sys
graph = missed_restart(next(graphs([DEMO])))
for path, good, stale in json.load(sys.stdin):
    for i, pins, a, b in replay(DEMO, graph, path):
        mark = '*' if a != b else ''
        if good[i] != a+mark or stale[i] != b+mark:
            raise ValueError((path, i, a, b))
`
execFileSync(process.env.PYTHON || 'python3',['-B','-c',script],{input:JSON.stringify(paths)})
console.log(paths.length,'mock DOM replays matched Python and the injected fault')
