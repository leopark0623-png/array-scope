'use strict';
const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
const html = fs.readFileSync('reshape.html','utf8');
const nodes = new Map([...html.matchAll(/ id="(\w+)"/g)].map(m=>[m[1],{}]));
const get = id=>nodes.get(id);
get('captures').textContent = html.match(/application\/json">(.+?)<\/script>/)[1];
get('shape').value = '2';
get('at').value = '23';
const buttons = [];
const document = {
  getElementById:get,
  querySelector:()=>({append:b=>buttons.push(b)}),
  createElement:()=>({setAttribute(k,v){this[k]=v;}}),
  querySelectorAll:()=>buttons
};
vm.runInNewContext(html.split('<script>')[1].split('</script>')[0],{document});
const cells = ()=>[...get('lanes').innerHTML.matchAll(/<dd>(.*?)<\/dd>/g)].map(m=>m[1]);
for(const n of [2,1]){
  get('shape').value = String(n);
  get('shape').onchange();
  assert.equal(+get('at').value,21+n);
  assert.equal(cells()[6],n===2?'10 , 12':'10 , 32');
  buttons[1].onclick();
  assert.equal(cells()[0],'Wait for address');
  assert.equal(cells()[4],'Issue write');
  get('next').onclick();
  assert.match(cells()[6],/^12 ,/);
  get('back').onclick();
  assert.equal(+get('at').value,13-n);
  for(const b of buttons){
    b.onclick();
    assert.equal(b['aria-pressed'],'true');
  }
  for(let t=0;t<50;t++){
    get('at').value = String(t);
    get('at').oninput();
    assert.equal(get('clock').textContent,'Clock '+String(t).padStart(2,'0')+' / 49');
    assert.equal(get('lanes').innerHTML.match(/ here"/g).length,2);
    assert.equal(get('back').disabled,t===0);
    assert.equal(get('next').disabled,t===49);
    const c = cells();
    assert.equal(c.length,8);
    const old = 21+n, tail = n===2?'12':'–';
    assert.equal(c[2],t<old?'– , –':(t<old+2?'10': '12')+' , '+(t>=old+2 && n===1?'32':tail));
    assert.equal(c[6],t<14-n?'– , –':(t<old?'12':'10')+' , '+(n===1?'32':t>=old?'12':'–'));
    assert.equal(c[3],t<49?'–':n===2?'[10] @ 49':'[10, 28] @ 49');
    assert.equal(c[7],t<43+n?'–':n===2?'[8] @ 45':'[8, 28] @ 44');
  }
}
console.log('100 replay positions and both sets of controls checked in Node');
