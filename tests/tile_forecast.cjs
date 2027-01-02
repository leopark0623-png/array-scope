// Exercise offline controls and grant cells without a layout engine.
const assert=require('node:assert/strict')
const html=require('node:fs').readFileSync('tile-forecast.html','utf8')
class Element {
  constructor(){this.children=[]}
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
require('node:vm').runInNewContext(html.split('<script>')[1].split('</script>')[0],{
  document:{getElementById:id=>ids[id],createElement:()=>new Element()}
})
assert.deepEqual(['old','saved','wins','loss'].map(k=>ids[k].textContent),['12,408','44,012','3,816','0'])
const focus=id=>ids[id].children.filter(e=>e.className.includes('focus')).map(e=>e.textContent)
assert.deepEqual(focus('right'),[321,1,'B✓','×','✓'])
ids.risk.onclick()
assert.deepEqual(focus('left'),[376,2,'·','✓','×'])
ids.dual.onclick()
assert.deepEqual(focus('right'),[419,3,'B✓','×','✓'])
ids.prev.onclick()
assert.deepEqual(focus('right'),[418,3,'B×','✓','×'])
ids.join.onclick()
assert.deepEqual(focus('left'),focus('right'))
for(const id of ['gain','risk','dual','join']){
  ids[id].onclick()
  const key=ids.seek.value
  for(const i of ['0','1','2']){
    ids.compare.value=i
    ids.compare.onchange()
    assert.equal(ids.rows.children.length,4)
    ids.seek.value=ids.seek.max
    ids.seek.oninput()
    ids.next.onclick()
    assert.equal(ids.seek.value,ids.seek.max)
    ids.home.onclick()
    assert.equal(ids.seek.value,key)
    assert.equal(ids.left.children.length,50)
    assert.equal(ids.right.children.length,50)
  }
}
console.log('4 witnesses, 12 comparisons and protected transfers passed in a mock DOM')
