// Event-time predictor for the three clipped jobs in pair_replay.py.
// All times are absolute. No trace or sweep data is needed.
function readBoundary(reset, delay, mask, keep) {
  if (!Number.isInteger(reset) || reset < 23 || reset > 38 ||
      !Number.isInteger(delay) || delay < 1 || delay > 64 ||
      !['1','0001'].includes(mask) || typeof keep !== 'boolean') {
    throw new RangeError('Invalid reset, delay, response mask or layout');
  }
  const period = mask.length;
  const requests = [];
  function book(name, issue, latency = 1) {
    const request = {name, issue, due:issue + latency};
    requests.push(request);
    // Later unit-latency requests may overtake the old read. Repack the
    // service calendar in due order, breaking ties by order of issue.
    let free = 0;
    const sorted = requests.slice().sort((a,b) => a.due-b.due || a.issue-b.issue);
    for (const r of sorted) {
      const start = Math.max(free, r.due);
      r.reply = start + (period-1 - start%period);
      if (r.reply === reset) r.reply += period;
      free = r.reply+1;
    }
    return request;
  }
  // Job 1 starts after reset 12. The retained layout skips the first
  // reload. The other layout reloads the pair at 30, then stores at 33.
  const candidate = keep ? 30 : 34;
  if (!keep && reset > candidate) book('prior',33);
  const old = reset > candidate ? book('old',candidate,delay) : null;
  let stalls = 0;
  function read(name, earliest, store) {
    // A retiring write still holds its address at the start of the edge.
    const issue = Math.max(earliest, store.reply+1);
    stalls += issue-earliest;
    return book(name,issue);
  }
  // Job 2. Three descriptor clocks, two input beats, three mesh steps,
  // then one merge per output group and a store for each spilled group.
  const head = keep ? null : book('head0',reset+10);
  const tail = book('tail0',reset+(keep ? 11 : 12));
  let next = reset+18;
  let head1;
  if (!keep) {
    const first = read('headRead1',next,head);
    head1 = book('head1',first.reply+2);
    next = first.reply+3;
  }
  const second = read('tailRead1',next,tail);
  const tail1 = book('tail1',second.reply+2);
  // The local first pair needs merge and output clocks in pass 2.
  next = second.reply+8;
  if (keep) next += 2;
  else next = read('headRead2',next,head1).reply+3;
  const last = read('tailRead2',next,tail1);
  const result = last.reply+2;
  const commit = Math.max(result,old ? old.reply : 0)+1;
  return {candidate, reply:old ? old.reply : null, result, commit, stalls,
          final:requests.filter(r => r.issue > reset).map(r => [r.issue,r.reply])};
}
if (typeof module !== 'undefined') module.exports = readBoundary;
