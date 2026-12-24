'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const {execFileSync} = require('node:child_process');
const root = path.resolve(__dirname, '..');
const read = file => fs.readFileSync(path.join(root,file),'utf8');
const html = read('grant-lab.html');
function element() {
  return {
    children: [],
    set textContent(v) { this.children = []; this.value = String(v); },
    get textContent() { return this.value; },
    setAttribute(k,v) { this[k] = v; },
    appendChild(n) { this.children.push(n); },
    click() { this.onclick(); }
  };
}
const nodes = new Map(Array.from(html.matchAll(/ id="([^"]+)"/g), m=>[m[1],element()]));
const get = id=>nodes.get(id);
const document = {createElement:element, getElementById:get};
const scripts = Array.from(html.matchAll(/<script(?: src="([^"]+)")?>([\s\S]*?)<\/script>/g),
  m=>m[1]?read(m[1]):m[2]);
const studies = vm.runInNewContext(scripts.join('\n')+'\nstudies',{document});
const reports = JSON.parse(read('examples/grant_search.json'));

function replay(study, clocks) {
  const lines = get('commands').textContent.split('\n');
  assert.equal(lines.length,3);
  assert.equal(lines.shift(),'make build/watch');
  const results = lines.map((line,i)=>{
    const input = line.match(/^echo '([^']+)' \| build\/watch --ingress --sideband --slow-read 0$/)[1];
    const expected = !i ? study.reference : !clocks.length ? study.baseline :
      study.reference+' burst '+clocks.length+' '+clocks.join(' ');
    assert.equal(input,expected);
    const events = execFileSync(path.join(root,'build','watch'),
      ['--ingress','--sideband','--slow-read','0'],{input:input+'\n',encoding:'utf8',stdio:['pipe','pipe','pipe']});
    return events.split('\n').filter(line=>line.startsWith('issue '));
  });
  assert.equal(results[0].length,55);
  if(clocks.length===4) assert.deepEqual(results[0],results[1]);
}
for (const [i,s] of studies.entries()) {
  get(i?'long':'short').click();
  const buttons = get('grants').children;
  assert.equal(buttons.length,i?79:71);
  assert.equal(get('track').children.length,s.idle);
  const click = t=>buttons.find(b=>Number(b.textContent)===t).click();
  assert.match(get('status').textContent,i?/152$/:/132$/);
  assert.equal(get('pins').children.length,2);
  get('hint').click();
  assert.deepEqual(buttons.filter(b=>b.className==='hint').map(b=>+b.textContent),Array.from(s.choices[3]));
  get('clear').click();
  assert.match(get('status').textContent,i?/89$/:/69$/);
  assert.match(get('pins').children[0].textContent,/VALID 1 +READY 0/);
  assert.match(get('pins').children[1].textContent,/VALID 0 +READY 0/);
  replay(s,[]);
  for (const clocks of reports[i].matches) {
    get('clear').click();
    clocks.slice().reverse().forEach(click);
    assert.equal(get('result').className,'pass');
    assert.equal(get('pins').children.length,0);
    assert.equal(get('track').children.filter(b=>b.className==='pick').length,4);
    const before = get('commands').textContent;
    click(0);
    assert.equal(get('commands').textContent,before);
    assert.match(get('tip').textContent,/Remove/);
    assert.deepEqual(buttons.filter(b=>b['aria-pressed']==='true').map(b=>+b.textContent),clocks);
    click(clocks[0]);
    assert.equal(get('result').className,'');
  }
  get('solve').click();
  replay(s,s.choices.map(g=>g[0]));
  get('near').click();
  assert.equal(get('result').className,'');
}
console.log('Grant lab controls, replay commands and 108 matches checked');
