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
assert.equal(nodes.presets.children.length,5);
for(const [i,target] of [336,726,732,488,74].entries()){
  nodes.presets.children[i].onclick();
  assert.equal(nodes.feedback.textContent,target);
}
const peaks=[0,0,0,0];
for(const [a,b] of data.cases){
  nodes.cut.value=a;nodes.back.value=b;
  for(const d of ['Missing','-2','2'])for(const e of ['Missing','-2','2']){
    nodes.d.value=d;nodes.e.value=e;
    const [fixed,feedback,worst]=ctx.draw();
    const i=2*(d!=='Missing')+(e!=='Missing');
    assert.equal(worst,[858,750,858,732][i]);
    assert.ok(fixed<=858 && feedback>=0 && feedback<=worst);
    peaks[i]=Math.max(peaks[i],feedback);
    assert.equal(nodes.delta.textContent,fixed-feedback);
    assert.equal(nodes.tracks.innerHTML.match(/gap /g).length,6);
  }
}
assert.deepEqual(peaks,[858,750,858,732]);
nodes.cut.value=62;nodes.back.value=20;nodes.cut.oninput();
assert.equal(nodes.back.value,63);
console.log('5 presets and 8910 replays passed, including report loss and boundary clamping');
