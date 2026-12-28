'use strict';
// This viewer accepts the complete reduced tile only. A different schedule
// requires a new contract for which lanes must carry a byte on each edge.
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
  function unpack(text) {
    const rows = lines(text,7,'Pins');
    if (rows.shift()!=='6') throw Error('Expected pin count 6.');
    return rows.map((line,t)=>{
      const words = line.split(' ');
      const mask = [0,1,3,3,2,0][t];
      const prefix = [Number(t===0),Number(t>0),2,2,mask,mask].join(' ');
      if (words.length!==8 || words.slice(0,6).join(' ')!==prefix)
        throw Error('Incompatible controls or lane masks at clock '+t+'. Expected '+prefix+'.');
      return words.slice(6).map((word,bus)=>{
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
    });
  }
  function parse(text) {
    const rows = lines(text,55,'CSV');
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
    return pins.flatMap(([west,north],t)=>{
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
  function check(pinText,csvText) {
    const pins = unpack(pinText), observed = parse(csvText);
    const changes = [];
    pins.forEach((pair,t)=>pair.forEach((lanes,b)=>lanes.forEach((x,i)=>{
      const old = reference[t][b][i];
      if (old!==x) changes.push({clock:t, bus:b?'north':'west', lane:i, old, value:x});
    })));
    const fixedCounts = Array(6).fill(0);
    const mismatch = [], counts = Array(6).fill(0);
    const samples = simulate(pins).map((expected,i)=>{
      const got = observed[i];
      if (fixed[i].some((x,k)=>x!==got[k])) fixedCounts[Math.floor(i/9)]++;
      const differences = fields.filter((_,k)=>expected[k]!==got[k]);
      const clock = Math.floor(i/9), pe = '('+Math.floor(i/3)%3+','+i%3+')';
      const sample = {clock,pe,expected,got,differences};
      if (differences.length) {
        mismatch.push(sample);
        counts[clock]++;
      }
      return sample;
    });
    const baseline = fixedCounts.reduce((a,b)=>a+b,0);
    return {changes,baseline,fixedCounts,mismatch,counts,samples};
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
    $('inspect').disabled = pending.some(Boolean);
    status.textContent = message;
  }
  function draw(report,t) {
    [...steps.children].forEach((b,i)=>b.setAttribute('aria-pressed',String(i===t)));
    $('edgeTitle').textContent = 'Clock '+t+' · '+(t?'advance':'reset')+' · '+report.counts[t]+' / 9 PE samples differ';
    body.replaceChildren();
    for (const s of report.samples.slice(9*t,9*t+9)) {
      const row = document.createElement('tr');
      const values = [s.pe,...s.expected.map((x,k)=>x===s.got[k]?String(x):x+' → '+s.got[k])];
      values.forEach((value,k)=>{
        const cell = document.createElement(k?'td':'th');
        cell.textContent = value;
        if (k && s.expected[k-1]!==s.got[k-1]) cell.className = 'delta';
        row.appendChild(cell);
      });
      body.appendChild(row);
    }
  }
  function inspect() {
    if (pending.some(Boolean)) return;
    invalidate('');
    let r;
    try { r = captureReader.check(pins.value,csv.value); }
    catch (e) { invalidate('Cannot compare. '+e.message); return; }
    const first = r.mismatch[0];
    status.textContent = (r.changes.length?'Changed inputs':'Original inputs')+' · '+
      (first?'Registers disagree with supplied pins':'Registers agree with supplied pins');
    $('driveChanges').textContent = r.changes.length ? r.changes.map(d=>
      'Clock '+d.clock+' · '+d.bus+' lane '+d.lane+' · '+d.old+' → '+d.value).join('\n') : 'All 12 operand bytes match the example.';
    $('differences').textContent = 'Different PE samples out of 54 · original pins '+r.baseline+
      ' · supplied pins '+r.mismatch.length+'. '+(first?'First difference with supplied pins at clock '+
        first.clock+', PE '+first.pe+' · '+first.differences.join(', ')+'.':'All five fields match at every edge.');
    r.counts.forEach((n,t)=>{
      const b = document.createElement('button');
      b.textContent = 'Clock '+t;
      const pair = document.createElement('span');
      pair.textContent = r.fixedCounts[t]+' / '+n;
      b.appendChild(pair);
      b.setAttribute('aria-label','Clock '+t+', original '+r.fixedCounts[t]+', supplied '+n);
      if (n) b.className = 'alert';
      b.onclick = ()=>draw(r,t);
      steps.appendChild(b);
    });
    draw(r,first?.clock??r.changes[0]?.clock??1);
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
  for (const key of ['clean','injected','moved','both']) {
    $(key).onclick = ()=>{
      files.forEach((_,i)=>cancel(i));
      pins.value = ['moved','both'].includes(key)?captureExamples.shifted:captureExamples.original;
      csv.value = captureExamples[key];
      inspect();
    };
  }
  $('moved').onclick();
}
