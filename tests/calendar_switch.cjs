// Run the page logic, then independently count all 25 sensor offsets per case.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const page=fs.readFileSync('calendar-switch.html','utf8');
const ui=Object.fromEntries([...page.matchAll(/\bid="(\w+)"/g)].map(m=>[m[1],{}]));
ui.capture.textContent=page.split('<script id="capture" type="application/json">')[1].split('</script>')[0];
for(const [,id,v] of page.matchAll(/<(?:input|select) [^>]*id="(\w+)"[^>]*?(?:><option )?value="(-?\d+)"/g))ui[id].value=v;
const {rows,plans,stats}=JSON.parse(ui.capture.textContent);
const model=vm.runInNewContext(page.split('<script>')[1].split('</script>')[0]+'\n;model',
  {document:{getElementById:id=>ui[id]}});
assert.equal(ui.loss.textContent,'+1686');
for(const [id,loss,relative,first] of [['worst',1686,504,2],['late',1338,0,49],
    ['last',1300,402,64],['quiet',432,168,0],['early',1590,336,3]]){
  const r=ui[id].onclick();
  assert.equal(r.first,first);
  assert.equal(+ui.loss.textContent,loss);
  assert.equal(+ui.delta.textContent,relative);
  assert.ok(!/NaN|Infinity/.test(ui.trace.innerHTML+ui.peaks.innerHTML));
}
ui.cut.value=64;
assert.equal(ui.cut.oninput().first,0);
assert.equal(ui.readings.textContent,'Actual 932, 924 · reported 932, 924 clocks');
ui.cursor.value=1;ui.cursor.oninput();
assert.match(ui.inspect.textContent,/Absolute start 2016 · duration 932/);
for(const [d,n,i,,peak,,,p,c,e,f] of stats){
  const r=model(d,n,p,c,e,f);
  assert.equal(r.lower,r.totals[3]);
  assert.equal(r.totals[i]-r.lower,peak);
}

// Uncompressed sweep. Build suffix costs once per boundary. Cache elapsed
// times by plan within a case but never merge the sensor error pairs.
const fixed=[17,32,51], P=2112;
let checked=0;
for(let d=0;d<2;d++)for(let n=1;n<=64;n++){
  const jobs=Array.from({length:64},(_,j)=>rows[j<n?d:1-d]);
  let costs=[new Int32Array(P)];
  for(let j=63;j>=1;j--){
    const next=[];
    for(let k=0;k<=Math.min(3,64-j);k++){
      const column=new Int32Array(P);
      for(let q=0;q<P;q++){
        const a=jobs[j][q][0],b=2+jobs[j][(q+2)%P][0];
        column[q]=Math.min(k<costs.length?a+costs[k][(q+a)%P]:Infinity,
                           k?b+costs[k-1][(q+b)%P]:Infinity);
      }
      next.push(column);
    }
    costs=next;
  }
  const totals=Array.from({length:3},()=>[0,0,0,0]);
  for(let p=0;p<P;p++)for(let c=0;c<=1;c++){
    const t=jobs[0][p][c],q=(p+t)%P,u=jobs[1][q][0],best=t+costs[3][q];
    function loss(plan){
      let time=t+u;
      for(let j=2;j<64;j++){
        if(plan.includes(j))time+=2;
        time+=jobs[j][(p+time)%P][0];
      }
      return time-best;
    }
    const baseline=loss(fixed),cache=new Map();
    for(let e=-2;e<=2;e++)for(let f=-2;f<=2;f++){
      const x=Math.floor((t+e)/64)-13,y=Math.floor((u+f)/16)-55;
      const k=x>=0&&x<3&&y>=0&&y<6?6*x+y:-1;
      if(!cache.has(k)){
        const [a,b]=plans[k]||[fixed,fixed];
        cache.set(k,[loss(a),loss(b),baseline]);
      }
      for(let i=0;i<3;i++){
        const v=cache.get(k)[i],r=totals[i];
        if(!e&&!f)r[0]+=v;
        r[1]=Math.max(r[1],v);
        r[2]+=v>1248;
        r[3]+=v>baseline;
      }
      checked++;
    }
  }
  totals.forEach((r,i)=>assert.deepEqual(r,stats[(64*d+n-1)*3+i].slice(3,7)));
}
assert.equal(checked,13516800);
console.log(checked,'cases per policy including both constant calendars, 384 peak replays and five presets passed');
