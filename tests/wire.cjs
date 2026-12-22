const assert = require('node:assert/strict');
const fs = require('node:fs'), vm = require('node:vm');
const page = fs.readFileSync('wire.html','utf8');
const item = ()=>({children:[],appendChild(x){this.children.push(x)},setAttribute(k,v){this[k]=v}});
const ui={};
for(const [,id] of page.matchAll(/ id="(\w+)"/g))ui[id]=item();
ui.data.textContent=page.split('id="data">')[1].split('</script>')[0];
vm.runInNewContext(page.split('<script>')[1].split('</script>')[0],
 {document:{getElementById:id=>ui[id],createElement:item}});
const buttons=ui.grid.children.flatMap(tr=>tr.children.flatMap(td=>td.children));
assert.equal(buttons.length,28);
assert.equal(ui.output.textContent,'[-16248,-510]');
ui.prev.onclick();
assert.equal(ui.route.textContent,'Clock 14 to 15');
ui.prev.onclick();
assert.equal(ui.route.textContent,'Clock 71 to 72');
ui.next.onclick();
const counts={rejected:0,masked:0,corrupted:0};
const lines=fs.readFileSync('examples/wire.csv','utf8').trim().split('\n').slice(1);
assert.equal(lines.length,28);
for(const line of lines){
 const [a,b,v,store,x,y]=line.split(',');
 const btn=buttons.find(el=>el['aria-label'].startsWith('Save '+a+', replace '+b+','));
 btn.onclick();
 assert.equal(buttons.filter(el=>el['aria-pressed']==='true').length,1);
 assert.equal(btn['aria-pressed'],'true');
 assert.equal(ui.route.textContent,'Clock '+a+' to '+b);
 assert.equal(ui.status.className,'tag '+v);
 assert.equal(ui.output.textContent,x?'['+x+','+y+']':'Run stopped');
 if(store)assert.ok(ui.edge.textContent.includes('store at '+store+'.'));
 counts[v]++;
}
assert.deepEqual(counts,{rejected:18,masked:1,corrupted:9});
ui.equal.onclick();
assert.equal(ui.route.textContent,'Clock 16 to 17');
assert.equal(ui.output.textContent,ui.ref.textContent);
assert.notEqual(ui.got.textContent,ui.want.textContent);
console.log('Checked all 28 transfer pairs, masking, navigation and CSV agreement.');
