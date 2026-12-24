'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const read = name => fs.readFileSync(path.join(__dirname,'..',name),'utf8');
const html = read('lend.html');
const source = read(html.match(/<script src="([^"]+)"/)[1]);
const data = JSON.parse(source.slice(source.indexOf('=')+1).trim().slice(0,-1));
function element(){
  return {children:[],offsetLeft:0,offsetWidth:34,clientWidth:360,focus(){},
    set textContent(v){this.children=[];this.text=String(v);},
    get textContent(){return this.text;},
    append(x){this.children.push(x);},setAttribute(k,v){this[k]=v;}};
}
const ui=Object.fromEntries(Array.from(html.matchAll(/ id="(\w+)"/g),m=>[m[1],element()]));
const masks=Array.from(html.matchAll(/<option value="(\d+)"/g),m=>m[1]);
ui.mask.value=masks[0];
const document={createElement:element,getElementById:k=>ui[k]};
require('node:vm').runInNewContext(source+'\n'+html.match(/<script>([\s\S]*?)<\/script>/)[1],{document});
let clocks=0,cells=0,errors=0;
for(const m of masks){
  ui.mask.value=m;
  ui.mask.onchange();
  for(const [i,budget] of ['20/1','20/2','15/2'].entries()){
    for(let j=1;j<=20;j++){
      const index=21*(i+1)+j;
      const [a,b]=data.cells[budget+'/'+m][j-1].map(k=>data.traces[k]);
      const failure=a.error||b.error;
      const d=b.end-a.end;
      const btn=ui.grid.children[index];
      assert.equal(btn.textContent,failure?'×':d>0?'+'+d:String(d));
      if(failure)errors++;
      btn.onclick();
      cells++;
      assert.equal(ui.grid.children[index]['aria-pressed'],'true');
      assert.equal(ui.grid.children.filter(x=>x['aria-pressed']==='true').length,1);
      ui.cut.onclick();
      assert.equal(ui.cursor.value,j);
      ui.split.onclick();
      if(!ui.split.disabled){
        assert.notEqual(a.rows[ui.cursor.value],b.rows[ui.cursor.value]);
        assert.deepEqual(a.rows.slice(0,ui.cursor.value),b.rows.slice(0,ui.cursor.value));
      }
      const end=Math.max(a.rows.length,b.rows.length)-1;
      assert.equal(ui.cursor.max,end);
      for(let t=0;t<=end;t++){
        ui.cursor.value=String(t);
        ui.cursor.oninput();
        assert.equal(ui.prev.disabled,t===0);
        assert.equal(ui.next.disabled,t===end);
        [a,b].forEach((v,k)=>{
          assert.equal(ui.cards.children[k].children[2].textContent,
                       data.rows[v.rows[t]]??'Capture ended');
        });
        clocks++;
      }
    }
  }
}
assert.equal(cells,180);
assert.equal(errors,4);
ui.benefit.onclick();
assert.match(ui.summary.textContent,/-2 clocks/);
ui.breach.onclick();
assert.match(ui.summary.textContent,/No timing/);
ui.cost.onclick();
assert.match(ui.summary.textContent,/\+2 clocks/);
ui.next.onclick();
assert.equal(ui.cursor.value,18);
ui.prev.onclick();
assert.equal(ui.cursor.value,17);
console.log('Verified',cells,'cells and',clocks,'paired clocks');
