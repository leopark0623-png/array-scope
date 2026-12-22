const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync('rotation.html','utf8');
const ui={};
for(const [,id] of html.matchAll(/ id="(\w+)"/g))ui[id]={setAttribute(k,v){this[k]=v;}};
ui.records.textContent=html.split('id="records">')[1].split('</script>')[0];
assert.equal(ui.records.textContent,fs.readFileSync('examples/rotation.csv','utf8'));
vm.runInNewContext(html.split('<script>')[1].split('</script>')[0],{document:{getElementById:k=>ui[k]}});
for(const [key,headline] of [['win','4 fewer'],['loss','7 more'],['edge','Both finish in 53']]){
  ui[key].onclick();
  assert.ok(ui.title.textContent.includes(headline));
  assert.equal(ui[key]['aria-pressed'],'true');
}
const data=ui.records.textContent.trim().split('\n').slice(1).map(x=>x.split(',').map(Number));
assert.equal(data.length,2640);
for(const [index,row] of data.entries()){
  ['mask','flight','reset','guard','bits'].forEach((k,j)=>{ui[k].value=String(row[j])});
  ui.bits.onchange();
  const base=index-index%4;
  const group=data.slice(base,base+4);
  const best=group.find(x=>x[8]===row[6]);
  assert.ok(ui.minimum.textContent.includes(best?'with '+best[4]+' sequence':'At three'));
  assert.ok(ui.note.textContent.includes('fixed '+row[9]+', rotate '+row[10]));
  assert.equal(ui.note.textContent.includes('different traffic'),row[11]!==row[12]);
  const scale=Math.max(...group.flatMap(x=>[x[7],x[8]]));
  const bars=Array.from(ui.chart.innerHTML.matchAll(/width:([0-9.]+)%/g),m=>Number(m[1]));
  const marks=Array.from(ui.chart.innerHTML.matchAll(/calc\(([0-9.]+)%/g),m=>Number(m[1]));
  assert.deepEqual(bars,group.flatMap(x=>x.slice(7,9).map(t=>100*t/scale)));
  assert.deepEqual(marks,group.flatMap(x=>x.slice(9,11).map(t=>100*t/scale)));
  assert.ok(ui.chart.innerHTML.includes('row active"><div><b>'+row[4]+' bit'));
}
console.log('Checked 2,640 selections, capacity markers and three rotation presets.');
