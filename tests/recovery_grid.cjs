'use strict';
const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
const read=f=>fs.readFileSync(f,'utf8');
const html=read('trace-reader.html');
const nodes=new Map([...html.matchAll(/ id="rg(\w+)"/g)].map(m=>[m[1],{}]));
const get=id=>nodes.get(id);
for (const m of html.matchAll(/<select id="rg(\w+)">(.+?)<\/select>/g)) {
  const values=[...m[2].matchAll(/<option( selected)?>([^<]+)<\/option>/g)];
  get(m[1]).options=values.map(v=>v[2]);
  get(m[1]).value=values.find(v=>v[1])[2];
}
for (const m of html.matchAll(/<input type="range" id="rg(\w+)" min="(\d+)" max="(\d+)" value="(\d+)"/g)) {
  get(m[1]).value=m[4];
  assert.deepEqual([+m[2],+m[3]],m[1]==='First'?[0,91]:[52,126]);
}
const scripts=[...html.matchAll(/<script src="(examples\/grid_recovery[^"]+)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,2);
const data=vm.runInNewContext(scripts.join('\n')+'\nrecoveryGrid',
  {document:{getElementById:id=>get(id.slice(2))}});
const svg=()=>get('Map').innerHTML;
const file='examples/recovery_grid.svg';
if(process.argv.includes('--write')) fs.writeFileSync(file,svg()+'\n');
assert.equal(svg()+'\n',read(file));
assert.match(get('Status').textContent,/51 and 111 finish in 152 clocks. Late by 5 clocks. Extending the window adds 10 misses/);
const pairs=[];
for(let end=1;end<=2;end++) for(let a=0;a<92;a++)
  for(let b=end===1?a+1:92;b<(end===1?92:127);b++) pairs.push([a,b]);
assert.equal(pairs.length,7406);
const runs=Array.from(data,r=>Array.from(r.times,c=>92+5*'ABCDEFGHIJKLMNOPQ'.indexOf(c)));
assert.equal(runs.length,9);
const map=get('Map');
map.querySelector=()=>({getBoundingClientRect:()=>({left:10,top:12,width:720,height:488})});
const click=(a,b)=>map.onclick({clientX:10+.8*(58.5+b*5),clientY:12+.8*(100.5+a*5)});
let count=0;
for(const ids of get('Ids').options) for(const mode of get('Mode').options) {
  const i=data.findIndex(r=>r.ids===+ids && r.mode===mode);
  get('Ids').value=ids;
  get('Mode').value=mode;
  for(const limit of get('Limit').options) {
    get('Limit').value=limit;
    get('Limit').oninput();
    // Decode the rendered orange runs in plot coordinates and compare
    // all 7,406 cells with the independent traversal in file order.
    const late=new Set();
    const path=svg().match(/<path d="([^"]*)" fill="#ffb670"/)[1];
    for(const match of path.matchAll(/M(\d+) (\d+)h(\d+)v5H(\d+)z/g)) {
      const a=(+match[2]-98)/5, start=(+match[1]-56)/5;
      assert.equal(match[1],match[4]);
      for(let b=start;b<start+(+match[3])/5;b++) late.add(a*127+b);
    }
    pairs.forEach(([a,b],k)=>assert.equal(late.delete(a*127+b),runs[i][93+k]>+limit));
    assert.equal(late.size,0);
    const miss=pairs.reduce((n,p,k)=>runs[i][93+k]>+limit && (n<0 || p[1]<pairs[n][1]) ? k : n,-1);
    assert.equal(get('Find').disabled,miss<0);
    get('Find').onclick();
    if(miss>=0) assert.deepEqual([+get('First').value,+get('Second').value],pairs[miss]);
    const expected=runs.map(r=>[Math.max(...r.slice(1,93)),Math.max(...r.slice(93)),
      r.slice(93,4279).filter(t=>t>+limit).length,r.slice(93).filter(t=>t>+limit).length]);
    for(const n of [0,90,91,4185,4186,7405,5799]) {
      const [a,b]=pairs[n];
      click(a,b);
      assert.equal(get('First').value,String(a));
      assert.equal(get('Second').value,String(b));
      const values=[...get('Rows').innerHTML.matchAll(/<td>(\d+)<\/td>/g)].map(m=>+m[1]);
      assert.deepEqual(values,expected.flatMap((v,j)=>[runs[j][93+n],...v]));
      assert.doesNotMatch(svg(),/NaN|undefined/);
      assert.ok(svg().includes(expected[i][2]+' early misses and '+expected[i][3]+' total misses'));
      count++;
    }
  }
}
click(91,126);
click(60,30);
assert.equal(get('Second').value,'126');
click(0,1);
get('First').value='91';
get('First').oninput();
assert.equal(get('Second').value,'92');
assert.equal(count,378);
console.log(count,'recovery grid selections checked');
