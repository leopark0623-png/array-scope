// Run the offline chart against a minimal DOM, including the cost boundary.
const assert=require('node:assert/strict')
const fs=require('node:fs')
const html=fs.readFileSync('decision-work.html','utf8')
const ids={}
for(const [,id] of html.matchAll(/ id="(\w+)"/g)){
  assert(!ids[id])
  ids[id]={setAttribute(k,v){this[k]=v}}
}
ids.dataset.textContent=html.split('id="dataset" type="application/json">')[1].split('</script>')[0]
require('node:vm').runInNewContext(html.split('<script>')[1].split('</script>')[0],{
  document:{getElementById:id=>ids[id]}
})
const values=key=>[0,1,2,3].map(i=>ids[key+i].textContent)
assert.deepEqual(values('s'),['11,242','959','4,103','2,747,226'])
assert.deepEqual(values('i'),['36,277','3,057','1,178','1,767,660'])
assert.match(ids.result.textContent,/25,035/)
ids.zero.onclick()
assert.deepEqual(values('i'),['0','0','16,800','0'])
ids.below.onclick()
assert.equal(ids.i0.textContent,'44,004')
ids.edge.onclick()
assert.deepEqual(values('i'),['44,012','3,816','173','1,986,129'])
assert.equal(ids.indexDot.cy,23)
assert.equal(ids.cursor.x1,ids.indexDot.cx)
ids.scanEnd.onclick()
assert.equal(ids.scanDot.cy,23)
assert.match(ids.indexPath.d,/H231\.4 V23\.000 H678$/)
assert.match(ids.scanPath.d,/H673\.4 V23\.000 H678$/)
ids.budget.value=2976
ids.budget.oninput()
assert.equal(ids.s0.textContent,'43,996')
ids.all.onclick()
assert.equal(ids.i3.textContent,'2,074,539')
assert.equal(ids.s3.textContent,'6,046,437')
assert.equal(ids.cursor.x1,678)
ids.exact.value=-1
ids.exact.onchange()
assert.equal(ids.s3.textContent,'0')
ids.sample.onclick()
assert.equal(ids.exact.value,512)
console.log('6 presets, numeric entry, slider and chart thresholds passed in a mock DOM')
