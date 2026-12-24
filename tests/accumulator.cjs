'use strict';
const fs=require('node:fs');
const vm=require('node:vm');
const assert=require('node:assert/strict');
const html=fs.readFileSync('accumulator.html','utf8');
const nodes=new Map();
function node(){
  return {style:{},children:[],setAttribute(k,v){this[k]=v;},
          appendChild(b){this.children.push(b);},
          set innerHTML(s){this.html=s;register(s);},
          get innerHTML(){return this.html;}};
}
function register(s){
  for(const [,id] of s.matchAll(/ id="([a-z0-9]+)"/g))nodes.set(id,node());
}
register(html);
const get=id=>nodes.get(id);
get('size').value='4';
const data=vm.runInNewContext(fs.readFileSync(html.match(/<script src="([^"]+)"/)[1],'utf8')+
  html.split('<script>')[1].split('</script>')[0]+'\nstudy',
  {document:{getElementById:get,createElement:node}});
const read=id=>Number(get(id).textContent.replaceAll(',',''));
let count=0;
for(const button of get('cases').children){
  button.onclick();
  assert.equal(button['aria-pressed'],'true');
  const kind=button.textContent;
  const track=data.tracks[kind];
  let total=0,updates=0;
  for(const [i,[clk,hold,v,a,,b,sum]] of track.entries()){
    get('seek').oninput({target:{value:String(i)}});
    if(v&&!hold){total+=a*b;updates++;}
    for(const id of ['reference','exact'])assert.equal(read(id),total);
    assert.equal(sum,total);
    assert.equal(read('signed'),total===2097152?-2097152:total);
    const bits=Array.from(get('word').innerHTML.matchAll(/>([01])</g),m=>m[1]).join('');
    assert.equal(bits.length,22);
    assert.equal(parseInt(bits,2),parseInt(get('code').textContent,16));
    assert.equal(parseInt(bits,2),Number(BigInt.asUintN(22,BigInt(total))));
    assert.equal(get('phase').textContent,hold?'Hold':v?'Accumulate':'No operands');
    assert(get('counter').textContent.startsWith('Clock '+clk+' / '));
    count++;
  }
  assert.equal(updates,128);
  assert(get('next').disabled);
  get('hold').onclick();
  assert.equal(get('phase').textContent,'Hold');
  get('last').onclick();
  assert.equal(get('seek').value,153);
  get('back').onclick();
  assert.equal(get('seek').value,152);
  get('next').onclick();
  assert.equal(read('exact'),total);
  for(const row of data.rows.filter(x=>x.kind===kind)){
    get('size').value=String(row.p);
    get('size').onchange();
    assert.equal(row.macs,128*row.p*row.p);
    for(const [j,w] of data.widths.entries()){
      assert.equal(read('count'+w),row.flips[j]);
      if(row.p===4)assert.equal(track.at(-1)[7+j],row.flips[j]);
    }
  }
}
assert.equal(count,805);
assert.equal(data.rows.length,15);
console.log(count,'mesh samples, all width comparisons and controls checked');
