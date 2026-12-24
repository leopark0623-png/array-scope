'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const html = fs.readFileSync('forecast.html','utf8');
const elements = new Map();
function element(){
  return {style:{},setAttribute(k,v){this[k]=v},appendChild(b){elements.set(b.id,b)}};
}
for (const m of html.matchAll(/ id="(\w+)"/g)) elements.set(m[1],element());
const get = id => elements.get(id);
get('reset').value='2';
get('data').textContent=html.match(/application\/json">(.+?)<\/script>/)[1];
const data=JSON.parse(get('data').textContent);
vm.runInNewContext(html.split('<script>')[1].split('</script>')[0],{
  document:{getElementById:get,createElement:element}
});
assert.match(get('headline').textContent,/4 clocks late/);
get('normal').onclick();
assert.match(get('headline').textContent,/exactly/);
const before=get('panels').innerHTML;
get('bit7').onclick();
assert.match(get('service').textContent,/Keep one/);
assert.equal(get('panels').innerHTML,before);
assert.deepEqual(data.bounds[7],[32,32]);
let checked=0;
for (const x of [2,4]){
  get('reset').value=String(x);
  get('reset').onchange();
  function check(mask){
    assert.ok(get('service').textContent.includes(mask));
    const cards=get('panels').innerHTML.split('<article>').slice(1);
    assert.equal(cards.length,3);
    data.rows[x][mask].forEach(([span,issues,returns],i)=>{
      assert.ok(span<=48);
      assert.ok(cards[i].includes('<strong>'+span+' clocks</strong>'));
      const fields=[...cards[i].matchAll(/<dd>([^<]*)<\/dd>/g)].map(m=>m[1]);
      assert.deepEqual(fields,[issues.join(', '),returns.slice(0,-2).join(', '),
        returns.slice(-2).join(', '),String(x+span)]);
      assert.equal(returns.at(-1)+7,x+span);
      assert.equal(cards[i].includes('meter late'),span>28);
      checked++;
    });
  }
  for(let i=1;i<=255;i++){
    get('dense').onclick();
    const mask=i.toString(2).padStart(8,'0');
    for(let j=0;j<8;j++) if(mask[j]==='0') get('bit'+j).onclick();
    check(mask);
  }
  get('lost').onclick();
  assert.equal(get('slots').style.display,'none');
  check(data.lost);
  get('shift').onclick();
  assert.equal(get('slots').style.display,'flex');
}
console.log(checked,'policy cards verified');
