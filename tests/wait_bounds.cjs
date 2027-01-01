const assert = require('node:assert/strict')
const html = require('node:fs').readFileSync('wait-bounds.html','utf8')
const nodes = {}, buttons = []
for (const [,id] of html.matchAll(/ id="(\w+)"/g)) {
  assert(!nodes[id])
  nodes[id]={}
}
nodes.r.value=nodes.w.value='10000000'
nodes.phase.value=1
nodes.demo.appendChild=b=>buttons.push(b)
const ctx={document:{getElementById:id=>nodes[id],createElement:()=>({})}}
require('node:vm').runInNewContext(html.split('<script>')[1].split('</script>')[0],ctx)
assert.equal(nodes.wPeak.textContent,16)
assert.match(nodes.bars.innerHTML,/grant at 16/)
nodes.apply.onclick()
assert.equal(nodes.rPeak.textContent,8)
assert(nodes.apply.disabled)
nodes.dense.onclick()
assert.equal(nodes.wPeak.textContent,4)
nodes.mixed.onclick()
assert.equal(nodes.period.textContent,55)
nodes.w.value='0'
nodes.w.oninput()
assert(nodes.result.hidden && nodes.error.textContent)
nodes.sparse.onclick()
assert(!nodes.result.hidden)
nodes.cold.checked=true
nodes.phase.value=0
nodes.cold.oninput()
assert.match(nodes.bars.innerHTML,/WRITE · 1 clock/)
nodes.phase.value=1
nodes.phase.oninput()
assert.match(nodes.bars.innerHTML,/WRITE · 16 clocks/)
const masks=[]
for(let n=1;n<=5;n++) for(let k=1;k<2**n;k++) masks.push(k.toString(2).padStart(n,'0'))
const pairs=masks.flatMap(r=>masks.map(w=>[r,w]))
pairs.push(['1'+'0'.repeat(63),'1'+'0'.repeat(63)],['101'.repeat(21),'0110'.repeat(16)],['11001','00000110101'])
const run=require('node:child_process').execFileSync
const rows=run('build/wait-states',[],{input:pairs.map(p=>p.join(' ')).join('\n')+'\n',encoding:'utf8'}).trim().split('\n')
assert.equal(rows.length,pairs.length)
const scores=new Map()
for(const [i,[r,w]] of pairs.entries()){
  const expected=rows[i].trim().split(' ').map(Number)
  const values=[]
  const cold=ctx.schedule(r,w,true),steady=ctx.schedule(r,w,false)
  for(let j=0;j<cold.period;j++){
    for(const m of [cold,steady]){
      const x=m.at(j)
      values.push(x.read,x.write)
    }
  }
  assert.deepEqual(values,expected)
  scores.set(r+' '+w,[0,2].map(k=>Math.max(...expected.filter((_,j)=>j%4>=k && j%4<k+2))))
}
for(const r of masks) for(const w of masks) for(const cold of [true,false]){
  const costs=Array.from(w,(_,i)=>scores.get(r+' '+w.slice(i)+w.slice(0,i))[cold?0:1])
  const minimum=Math.min(...costs)
  const pick=ctx.bestShift(r,w,cold)
  assert.equal(pick.score,minimum)
  assert.equal(pick.shift,costs.indexOf(minimum))
}
const report=run(process.env.PYTHON || 'python3',['-B','examples/wait_bounds.py','--matrix'],{encoding:'utf8'})
assert.equal(buttons.length,8)
for(const line of report.trim().split('\n').slice(1)){
  const [shift,bits,r,w,,,total]=line.split(' ')
  const b=buttons[shift]
  b.onclick()
  assert.equal(nodes.w.value,bits)
  assert.equal(nodes.rPeak.textContent,Number(r))
  assert.equal(nodes.wPeak.textContent,Number(w))
  assert(b.innerHTML.includes(total+' clk'))
}
console.log(rows.length+' controller comparisons, 6498 shift selections, 8 matrix presets and offline controls passed')
