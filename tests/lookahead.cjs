// Offline event handlers with a minimal DOM. Layout is outside this test.
const assert=require('node:assert/strict')
const html=require('node:fs').readFileSync('lookahead.html','utf8')
class Element {
  constructor(){this.children=[];this.style={}}
  setAttribute(k,v){this[k]=v}
  append(child){this.children.push(child)}
  replaceChildren(){this.children=[]}
}
const ids={}
for(const [,id] of html.matchAll(/ id="(\w+)"/g)){
  assert(!ids[id])
  ids[id]=new Element()
}
ids.dataset.textContent=html.split('id="dataset" type="application/json">')[1].split('</script>')[0]
const data=JSON.parse(ids.dataset.textContent)
require('node:vm').runInNewContext(html.split('<script>')[1].split('</script>')[0],{
  document:{getElementById:id=>ids[id],createElement:()=>new Element()}
})
assert.equal(ids.current.textContent,'12,408')
assert.equal(ids.previous.textContent,'1,440')
assert.equal(ids.slower.textContent,'0')
assert.match(ids.detail.textContent,/saves 83 clocks/)
ids.loss.onclick()
assert.match(ids.detail.textContent,/loses 41 clocks/)
assert.equal(data.length,15)
assert.equal(ids.shapes.children.length,5)
assert.equal(ids.idle.children.length,3)
for(const group of data){
  ids.shapes.value=group.shapes.map(s=>s.join(' × ')).join('  /  ')
  ids.shapes.onchange()
  ids.idle.value=String(group.pause)
  ids.idle.onchange()
  group.metrics.forEach((m,i)=>{
    const cells=ids.metrics.children[i].children
    assert.deepEqual(cells.slice(1).map(c=>Number(String(c.textContent).replaceAll(',',''))),[m[2],m[3],m[5],m[6]])
    const width=parseFloat(cells[4].children[0].style.width)
    assert(width>=0 && width<=100)
  })
  for(const kind of ['gain','loss']){
    ids[kind].onclick()
    assert.equal(ids[kind]['aria-pressed'],'true')
    group[kind].rows.forEach((row,i)=>{
      for(let j=0;j<6;j++)assert.equal(ids.events.children[j].children[i+1].textContent,row[j])
      assert.equal(row[5],Math.max(row[3],row[4]))
      assert.deepEqual(ids.requests.children[i].children.slice(1).map(c=>c.textContent),
                       row[6].map(([t,ok])=>t+(ok?' ✓':' ×')))
    })
  }
}
console.log('15 comparisons and 30 replays passed in a mock DOM')
