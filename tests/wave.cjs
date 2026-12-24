'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const html = fs.readFileSync('wave.html','utf8');
assert(!html.includes('<script src='));
const nodes = new Map(Array.from(html.matchAll(/ id="([a-z]+)"/g), m=>[m[1],{style:{},selectedIndex:0}]));
const get = id=>nodes.get(id);
get('rail').children = Array.from({length:65},()=>({classList:{add(){},remove(){}}}));
const ctx = vm.createContext({window:{},document:{getElementById:get}});
for (const match of html.matchAll(/<script>([\s\S]*?)<\/script>/g)) vm.runInContext(match[1],ctx);
const captures = ctx.window.captures;
assert.equal(captures.length,3);
let cells = 0;
for (const [i,run] of captures.entries()) {
  get('pick').selectedIndex=i;
  get('pick').onchange();
  assert.equal(get('seek').value,[50,1,0][i]);
  assert.match(get('intro').textContent,/Synthetic C\+\+/);
  if (i<2) {
    assert.equal(get('headline').textContent,'First difference at VCD #'+[505000,15000][i]);
    assert.match(get('rows').innerHTML,/>6059<\/td><td>6060</);
  }
  for (const [t,[,,,truth,changes]] of run.frames.entries()) {
    get('seek').oninput({target:{value:String(t)}});
    assert.ok(get('state').textContent.endsWith('VCD #'+(5000+t*10000)+' × 1ps'));
    for (const [pos,expected] of truth.entries()) {
      get('grid').onclick({target:{closest:()=>({dataset:{id:String(pos)}})}});
      const values = Array.from(get('rows').innerHTML.matchAll(/<td>(-?\d+)<\/td>/g),m=>Number(m[1]));
      const observed = changes[pos] || expected;
      assert.deepEqual(values,Array.from(expected).flatMap((x,k)=>[x,observed[k]]));
      cells++;
    }
  }
  get('first').onclick();
  assert.equal(get('seek').value,[50,1,0][i]);
}
assert.equal(cells,528);
console.log('Verified',cells,'PE selections and all VCD timestamps');
