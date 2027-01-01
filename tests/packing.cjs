const assert=require('node:assert/strict');
const html=require('node:fs').readFileSync('packing.html','utf8');
const nodes={};
for(const [,id] of html.matchAll(/ id="(\w+)"/g)){
  assert(!nodes[id]);
  nodes[id]={querySelector(q){
    assert(this.innerHTML.includes(q.slice(1,-1)));
    return {focus(){}};
  }};
}
nodes.runs.textContent=html.split('id="runs">')[1].split('</script>')[0];
const runs=JSON.parse(nodes.runs.textContent);
for(const id of ['phase','width']){
  nodes[id].value=html.split('id="'+id+'"')[1].match(/value="(\d+)"/)[1];
}
require('node:vm').runInNewContext(html.split('<script>')[1].split('</script>')[0],{
  document:{getElementById:id=>nodes[id]}
});
function click(id,key,v){
  nodes[id].onclick({target:{closest:()=>({dataset:{[key]:String(v)}})}});
}
function selected(id,key,v){
  const content=nodes[id].innerHTML;
  assert.equal(content.split('aria-pressed="true"').length,2);
  assert(content.includes('data-'+key+'="'+v+'" aria-pressed="true"'));
}
function split(){
  assert.match(nodes.when.textContent,/clock 15 · accepted at 19/);
  assert.match(nodes.history.textContent,/C\[0,1\] lane 3 carries 0xff at bus slot 0/);
  assert.match(nodes.fan.textContent,/7 bytes from 3 source words/);
}
split();
nodes.aligned.onclick();
assert.match(nodes.history.textContent,/0xff at bus slot 7/);
assert.match(nodes.fan.textContent,/8 bytes from 2 source words/);
let checked=0;
for(let p=0;p<5;p++){
  nodes.phase.value=p;
  nodes.phase.oninput();
  for(let w=1;w<=16;w++){
    click('plot','width',w);
    selected('plot','width',w);
    assert.equal(nodes.widthText.textContent,w+' B');
    const [cycles,peak,total,beats,words]=runs[w-1][p];
    assert.deepEqual(Array.from(nodes.stats.innerHTML.matchAll(/<b>(\d+)/g),m=>+m[1]),[cycles,beats.length,peak,total]);
    assert.deepEqual(Array.from(nodes.matrix.innerHTML.matchAll(/<\/span>(-?\d+)/g),m=>+m[1]),[5,-3,9,10,-6,18,15,-9,27]);
    let k=0;
    for(const [start,end,bytes] of beats){
      for(let n=0;n<bytes.length/2;n++,k++){
        const word=Math.floor(k/4),lane=k%4;
        const [tile,z,i,j,done,sum]=words[word];
        if(!lane)click('matrix','word',word);
        nodes.lane.value=String(lane);
        nodes.lane.oninput();
        selected('lanes','byte',k);
        click('lanes','byte',k);
        selected('matrix','word',word);
        const byte=((sum>>>(8*lane))&255).toString(16).padStart(2,'0');
        assert.equal(bytes.slice(2*n,2*n+2),byte);
        assert(nodes.history.textContent.includes('C['+i+','+j+'] lane '+lane+' carries 0x'+byte+' at bus slot '+n+'.'));
        assert(nodes.history.textContent.includes('address '+(4*(3*i+j)+lane)+' in'));
        assert(nodes.cell.textContent.includes('Tile '+tile+' · PE '+z+' consumed its final token at clock '+done+'.'));
        assert(nodes.when.textContent.includes('clock '+start+' · accepted at '+end+' · '+(end-start)+' blocked'));
        checked++;
      }
    }
    assert.equal(k,36);
  }
}
nodes.example.onclick();
split();
assert.equal(checked,2880);
console.log(checked,'byte positions checked across 80 width and phase combinations');
