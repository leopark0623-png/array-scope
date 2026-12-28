'use strict';
// This viewer accepts the complete reduced tile only. Step counts enabled
// edges. A zero bus on a disabled edge must not flush the previous state.
const captureReader = (() => {
  const fields = ['e_valid','east','s_valid','south','sum'];
  const limits = [[0,1],[-128,127],[0,1],[-128,127],[-2147483648,2147483647]];
  const limit = 8192;
  function lines(text, count, label) {
    if (text.length > limit || /[^\x20-\x7e\r\n]/.test(text))
      throw Error(label+' must be ASCII text up to 8192 bytes.');
    const rows = text.replace(/\r\n/g,'\n').split('\n');
    if (rows.at(-1)==='') rows.pop();
    if (rows.length!==count || rows.some(r=>r.includes('\r')))
      throw Error(label+' needs exactly '+count+' lines including its header.');
    return rows;
  }
  function unpack(text,allowHolds=false) {
    const header = text.split('\n',1)[0].replace(/\r$/,'');
    if (!(allowHolds?/^(?:[6-9]|1[0-2])$/:/^6$/).test(header))
      throw Error(allowHolds?'Expected 6 to 12 clocks.':'Expected 6 clocks. Enable holds for longer traces.');
    const rows = lines(text,Number(header)+1,'Pins');
    rows.shift();
    let step = 0;
    const schedule = rows.map((line,t)=>{
      const words = line.split(' ');
      const go = t>0 && (!allowHolds || words[1]==='1');
      if (go) step++;
      if (step>5) throw Error('Extra advance at clock '+t+'.');
      const mask = go ? [0,1,3,3,2,0][step] : 0;
      const prefix = [Number(t===0),Number(go),2,2,mask,mask].join(' ');
      if (words.length!==8 || words.slice(0,6).join(' ')!==prefix)
        throw Error('Incompatible controls or lane masks at clock '+t+'. Expected '+prefix+'.');
      const buses = words.slice(6).map((word,bus)=>{
        const name = (bus?'north':'west')+' at clock '+t;
        if (!/^(0|[1-9a-f][0-9a-f]{0,3})$/.test(word))
          throw Error('Invalid hex bus word on '+name+'.');
        const data = parseInt(word,16);
        return [0,1].map(i=>{
          const byte = (data >> (8*i)) & 255;
          if (mask & (1<<i)) return byte<128 ? byte : byte-256;
          if (byte) throw Error('Nonzero inactive lane '+i+' on '+name+'.');
          return null;
        });
      });
      return {kind:!t?'reset':go?'advance':'hold',step,buses};
    });
    if (step!==5) throw Error('Incomplete drive. Expected five advances.');
    return schedule;
  }
  function parse(text,clocks) {
    const rows = lines(text,9*clocks+1,'CSV');
    if (rows.shift()!=='clock,row,col,'+fields.join(',')) throw Error('Wrong register CSV header.');
    return rows.map((line,i)=>{
      const location = [Math.floor(i/9),Math.floor(i/3)%3,i%3].join(',');
      const tokens = line.split(',');
      if (tokens.length!==8 || tokens.slice(0,3).join(',')!==location)
        throw Error('CSV line '+(i+2)+' needs eight fields starting with '+location+'.');
      return tokens.slice(3).map((word,k)=>{
        const value = Number(word);
        if (!/^-?[0-9]{1,11}$/.test(word) || value<limits[k][0] || value>limits[k][1])
          throw Error('Invalid '+fields[k]+' on CSV line '+(i+2)+'.');
        return value;
      });
    });
  }
  function simulate(pins) {
    let previous;
    return pins.flatMap(({kind,buses:[west,north]},t)=>{
      if (kind==='hold') return previous;
      const next = Array.from({length:9},(_,p)=>{
        const r = Math.floor(p/3), c = p%3;
        if (!t || r===2 || c===2) return [0,0,0,0,0];
        const a = c===0 ? west[r] : previous[p-1][0] ? previous[p-1][1] : null;
        const b = r===0 ? north[c] : previous[p-3][2] ? previous[p-3][3] : null;
        const product = a===null || b===null ? 0 : a*b;
        return [Number(a!==null),a??0,Number(b!==null),b??0,previous[p][4]+product];
      });
      previous = next;
      return next;
    });
  }
  const reference = unpack(captureExamples.original);
  const fixed = simulate(reference);
  function check(pinText,csvText,allowHolds=false) {
    const pins = unpack(pinText,allowHolds), observed = parse(csvText,pins.length);
    const changes = [];
    pins.forEach(({kind,step,buses},t)=>{
      if (kind!=='advance') return;
      buses.forEach((lanes,b)=>lanes.forEach((x,i)=>{
        const old = reference[step].buses[b][i];
        if (old!==x) changes.push({clock:t, bus:b?'north':'west', lane:i, old, value:x});
      }));
    });
    const fixedCounts = Array(pins.length).fill(0);
    const mismatch = [], counts = Array(pins.length).fill(0);
    const movement = [];
    const samples = simulate(pins).map((expected,i)=>{
      const got = observed[i];
      const edge = pins[Math.floor(i/9)];
      // Keep the supplied timing for the original-operand comparison.
      if (fixed[9*edge.step+i%9].some((x,k)=>x!==got[k])) fixedCounts[Math.floor(i/9)]++;
      const differences = fields.filter((_,k)=>expected[k]!==got[k]);
      const clock = Math.floor(i/9), pe = '('+Math.floor(i/3)%3+','+i%3+')';
      // An inherited error may be perfectly stable. Conversely a register
      // can recover to its expected value on a hold and still violate it.
      const moved = edge.kind==='hold' ? fields.filter((_,k)=>observed[i-9][k]!==got[k]) : [];
      const sample = {clock,pe,expected,got,differences,moved};
      if (moved.length) movement.push(sample);
      if (differences.length) {
        mismatch.push(sample);
        counts[clock]++;
      }
      return sample;
    });
    const baseline = fixedCounts.reduce((a,b)=>a+b,0);
    return {changes,baseline,fixedCounts,mismatch,counts,samples,movement,schedule:pins};
  }
  return {check,limit,fields};
})();

if (typeof document!=='undefined') {
  const $ = id=>document.getElementById(id);
  const pins = $('pinText'), csv = $('csvText'), status = $('captureStatus');
  const body = $('registerRows'), steps = $('captureSteps'), result = $('captureResult');
  const files = [$('pinFile'),$('csvFile')], boxes = [pins,csv];
  const pending = [false,false], version = [0,0];
  function invalidate(message) {
    result.hidden = true;
    steps.replaceChildren();
    body.replaceChildren();
    $('differences').textContent = '';
    $('driveChanges').textContent = '';
    $('holdSummary').textContent = '';
    $('heldDetail').textContent = '';
    $('comparison').onclick = $('transition').onclick = null;
    $('inspect').disabled = pending.some(Boolean);
    status.textContent = message;
  }
  function draw(report,t,transition=false) {
    [...steps.children].forEach((b,i)=>b.setAttribute('aria-pressed',String(i===t)));
    const {kind,step} = report.schedule[t];
    $('edgeTitle').textContent = 'Clock '+t+' · '+kind+' · '+step+' of 5 advances · '+report.counts[t]+' / 9 PE samples differ';
    const motions = report.movement.filter(s=>s.clock===t);
    $('heldDetail').textContent = kind!=='hold' ? '' : motions.length ?
      motions.map(s=>'PE '+s.pe+' changed '+s.moved.join(', ')).join(' · ') :
      'All registers held their observed values, including any earlier errors.';
    $('comparison').onclick = ()=>draw(report,t,false);
    $('transition').onclick = kind==='hold'?()=>draw(report,t,true):null;
    $('transition').hidden = kind!=='hold';
    $('comparison').setAttribute('aria-pressed',String(!transition));
    $('transition').setAttribute('aria-pressed',String(transition));
    $('tableLegend').textContent = transition ?
      'Hold check · arrows show observed changes since clock '+(t-1)+'. Each register must stay constant.' :
      'Numerical check · arrows show differences from the model driven by the supplied pins.';
    body.replaceChildren();
    for (let i=9*t;i<9*(t+1);i++) {
      const s = report.samples[i];
      const left = transition ? report.samples[i-9].got : s.expected;
      const row = document.createElement('tr');
      const values = [s.pe,...left.map((x,k)=>x===s.got[k]?String(x):x+' → '+s.got[k])];
      values.forEach((value,k)=>{
        const cell = document.createElement(k?'td':'th');
        cell.textContent = value;
        if (k && left[k-1]!==s.got[k-1]) cell.className = transition?'unstable':'delta';
        row.appendChild(cell);
      });
      body.appendChild(row);
    }
  }
  function inspect() {
    if (pending.some(Boolean)) return;
    invalidate('');
    let r;
    try { r = captureReader.check(pins.value,csv.value,$('allowHolds').checked); }
    catch (e) { invalidate('Cannot compare. '+e.message); return; }
    const first = r.mismatch[0];
    status.textContent = (r.changes.length?'Changed inputs':'Original inputs')+' · '+
      (first?'Registers disagree with supplied pins':'Registers agree with supplied pins');
    $('driveChanges').textContent = r.changes.length ? r.changes.map(d=>
      'Clock '+d.clock+' · '+d.bus+' lane '+d.lane+' · '+d.old+' → '+d.value).join('\n') : 'All 12 operand bytes match the example.';
    $('differences').textContent = 'Different PE samples out of '+r.samples.length+' · original pins '+r.baseline+
      ' · supplied pins '+r.mismatch.length+'. '+(first?'First difference with supplied pins at clock '+
        first.clock+', PE '+first.pe+' · '+first.differences.join(', ')+'.':'All five fields match at every edge.');
    const firstMove = r.movement[0];
    $('holdSummary').textContent = r.schedule.length===6 ? '' :
      (r.schedule.length-6)+' holds · '+r.movement.length+' PE changes during holds'+
      (firstMove?' · first at clock '+firstMove.clock+', PE '+firstMove.pe:'')+'.';
    r.counts.forEach((n,t)=>{
      const b = document.createElement('button');
      const {kind,step} = r.schedule[t];
      b.textContent = t+' · '+(kind==='advance'?'step '+step:kind);
      const pair = document.createElement('span');
      pair.textContent = r.fixedCounts[t]+' / '+n;
      b.appendChild(pair);
      b.setAttribute('aria-label','Clock '+t+', '+kind+', step '+step+', original '+r.fixedCounts[t]+', supplied '+n);
      if (n) b.className = 'alert';
      if (r.movement.some(s=>s.clock===t)) {
        const mark = document.createElement('span');
        mark.className = 'motion';
        mark.textContent = 'Changed';
        b.appendChild(mark);
      }
      b.onclick = ()=>draw(r,t,!n && r.movement.some(s=>s.clock===t));
      steps.appendChild(b);
    });
    draw(r,first?.clock??r.changes[0]?.clock??(r.schedule.length>6?r.schedule.findIndex(e=>e.kind==='hold'):1));
    result.hidden = false;
  }
  function cancel(i) {
    version[i]++;
    pending[i] = false;
    files[i].value = '';
  }
  files.forEach((input,i)=>{
    boxes[i].oninput = ()=>{
      cancel(i);
      invalidate('Edited. Compare the pair again.');
    };
    input.onchange = async ()=>{
      const file = input.files[0];
      if (!file) return;
      const id = ++version[i];
      pending[i] = true;
      boxes[i].value = '';
      invalidate('Reading local file…');
      try {
        if (file.size>captureReader.limit) throw Error('File exceeds 8192 bytes.');
        const bytes = new Uint8Array(await file.arrayBuffer());
        if (id!==version[i]) return;
        const raw = String.fromCharCode(...bytes);
        if (/[^\x00-\x7f]|\r(?!\n)/.test(raw)) throw Error('Use ASCII with LF or CRLF lines.');
        boxes[i].value = raw;
        pending[i] = false;
        invalidate('File loaded. Compare the pair again.');
      } catch (e) {
        if (id!==version[i]) return;
        cancel(i);
        invalidate('Cannot load '+(i?'CSV':'pins')+'. '+e.message);
      }
    };
  });
  $('inspect').onclick = inspect;
  $('allowHolds').onchange = ()=>invalidate('Timing mode changed. Compare again.');
  const timed = ['held','early','late','inherited','zeroLate'];
  for (const key of ['clean','injected','moved','both',...timed]) {
    $(key).onclick = ()=>{
      files.forEach((_,i)=>cancel(i));
      $('allowHolds').checked = timed.includes(key);
      pins.value = key==='zeroLate'?captureExamples.zeroPins:timed.includes(key)?captureExamples.schedule:
        ['moved','both'].includes(key)?captureExamples.shifted:captureExamples.original;
      csv.value = captureExamples[key];
      inspect();
    };
  }
  if (typeof location!=='undefined' && location.hash==='#holds') $('late').onclick();
  else $('moved').onclick();
}
