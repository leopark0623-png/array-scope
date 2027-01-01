const assert=require('node:assert/strict')
const html=require('node:fs').readFileSync('output-banks.html','utf8')
const nodes={},buttons=[]
for(const [,id] of html.matchAll(/ id="(\w+)"/g)){
  assert(!nodes[id])
  nodes[id]={}
}
nodes.bits.appendChild=b=>buttons.push(b)
nodes.shape.value='1'
nodes.policy.value='reread'
nodes.data.textContent=html.split('id="data">')[1].split('</script>')[0]
const records=JSON.parse(nodes.data.textContent)
require('node:vm').runInNewContext(html.split('<script>')[1].split('</script>')[0],{
  document:{getElementById:id=>nodes[id],createElement:()=>({setAttribute(k,v){this[k]=v}})}
})
assert.equal(buttons.length,7)
let count=0
for(const cols of ['1','2','3']){
  nodes.shape.value=cols
  nodes.shape.onchange()
  for(const policy of ['reread','reuse']){
    nodes.policy.value=policy
    nodes.policy.onchange()
    const [plans,rows]=records[cols+'-'+policy]
    assert.equal(rows.length,127)
    for(let n=127;n>=1;n--){
      const bits=n.toString(2).padStart(7,'0')
      for(const bit of '10')buttons.forEach((b,i)=>{
        if(bits[i]===bit && b.textContent!==bit){
          assert(!b.disabled)
          b.onclick()
        }
      })
      assert.equal(buttons.map(b=>b.textContent).join(''),bits)
      if((n&(n-1))===0){
        const last=buttons.find(b=>b.disabled)
        last.onclick()
        assert.equal(last.textContent,'1')
      }
      const cards=nodes.compare.innerHTML.split('<article>').slice(1)
      assert.equal(cards.length,4)
      const runs=rows[n-1]
      assert.deepEqual(runs[0],runs[3])
      const gap=runs[1][0]-runs[2][0]
      assert(nodes.summary.innerHTML.includes(!gap?'tie.':gap>0?'XOR saves':'Linear saves'))
      cards.forEach((card,k)=>{
        const [end,times,offers]=runs[k]
        assert(card.includes('<em>'+end+' clocks</em>'))
        const bars=[...card.matchAll(/<i class="(\w*)"/g)].map(m=>m[1])
        assert.equal(bars.indexOf('end'),end-1)
        assert.deepEqual(bars.flatMap((b,t)=>b==='a'?[t]:[]),offers.map(x=>x[1]))
        assert.equal(bars.filter(x=>x==='h').length,offers.reduce((v,[s,t])=>v+t-s,0))
        const rows=[...card.matchAll(/<tr><td>(\d+)<\/td><td>(\d+) \+(\d+)<\/td><td>([^<]*)</g)]
        assert.deepEqual(rows.map(m=>Number(m[1])),times)
        const [plan,reads]=plans[k]
        let cursor=0
        rows.forEach((m,i)=>{
          const [tile,offset,,a,b]=plan[i]
          assert.equal(Number(m[2]),tile)
          assert.equal(Number(m[3]),offset)
          for(const w of [a,b])if(w>=0){
            if(!k)assert(m[4].includes('W'+w))
            else{
              const [index,bank,address,cell]=reads[cursor++]
              assert.equal(index,w)
              assert(m[4].includes('P'+cell+' '+bank+'/'+address))
            }
          }
        })
        assert.equal(cursor,reads.length)
      })
      count++
    }
  }
}
console.log(count,'mask, shape and split-word selections checked across four configurations')
