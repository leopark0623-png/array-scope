// Exercise page logic in a minimal DOM. Layout requires a browser.
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const html=fs.readFileSync('late-feedback.html','utf8');
function element(){return {children:[],appendChild(child){this.children.push(child)}}}
const nodes=Object.fromEntries([...html.matchAll(/ id="([\w-]+)"/g)].map(m=>[m[1],element()]));
nodes.data.textContent=html.split('id="data">')[1].split('</script>')[0];
nodes.cut.value=43;
nodes.back.value=44;
const ctx=vm.createContext({document:{getElementById:id=>nodes[id],createElement:element}});
vm.runInContext(html.split('<script>')[1].split('</script>')[0],ctx);
const data=JSON.parse(nodes.data.textContent);
assert.equal(nodes.presets.children.length,7);
for(const [i,target] of [336,726,732,488,74,444,710].entries()){
  nodes.presets.children[i].onclick();
  assert.equal(nodes.feedback.textContent,target);
}
nodes.presets.children[1].onclick();
assert.equal(nodes.adaptive.textContent,460);
nodes.extra.value='Missing';
nodes.extra.oninput();
assert.equal(nodes.adaptive.textContent,726);
assert.deepEqual([...nodes.below.onclick()],[81,30,0]);
assert.deepEqual([...nodes.at.onclick()],[84,32,4]);
const peaks=[0,0,0,0];
for(const [a,b] of data.cases){
  nodes.cut.value=a;nodes.back.value=b;
  for(const d of ['Missing','-2','2'])for(const e of ['Missing','-2','2']){
    nodes.d.value=d;nodes.e.value=e;
    nodes.extra.value='0';
    const [fixed,feedback,worst,adaptive,bound]=ctx.draw();
    const i=2*(d!=='Missing')+(e!=='Missing');
    assert.equal(worst,[858,750,858,732][i]);
    assert.ok(fixed<=858 && feedback>=0 && feedback<=worst);
    assert.equal(bound,[858,750,858,710][i]);
    assert.ok(adaptive>=0 && adaptive<=bound);
    if(i!==3)assert.equal(adaptive,feedback);
    peaks[i]=Math.max(peaks[i],feedback);
    assert.equal(nodes.delta.textContent,feedback-adaptive);
    assert.equal(nodes.tracks.innerHTML.match(/gap /g).length,9);
  }
}
assert.deepEqual(peaks,[858,750,858,732]);
nodes.cut.value=62;nodes.back.value=20;nodes.cut.oninput();
assert.equal(nodes.back.value,63);
let wins=0,ties=0,losses=0,peak=0;
for(const [a,b] of data.cases){
  nodes.cut.value=a;nodes.back.value=b;
  let before=0,after=0;
  for(const d of [-2,2])for(const e of [-2,2])for(const extra of [-2,2]){
    nodes.d.value=d;nodes.e.value=e;nodes.extra.value=extra;
    const [,g,,h]=ctx.draw();
    before=Math.max(before,g);after=Math.max(after,h);
  }
  peak=Math.max(peak,after);
  if(before>after)wins++;else if(before===after)ties++;else losses++;
}
assert.deepEqual([wins,ties,losses,peak],[276,511,203,710]);
console.log('7 presets, both proof limits and 16830 replays passed');
