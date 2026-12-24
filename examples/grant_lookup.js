'use strict';
// A child exists only when selecting that clock can change service before
// or on the first mismatch. Keep the selected clocks in chronological order.
function firstDifference(study, clocks) {
  let key = '';
  for (const t of clocks) {
    const next = key ? key + ',' + t : String(t);
    if (Object.prototype.hasOwnProperty.call(study.cuts, next)) key = next;
  }
  return study.cuts[key];
}

function stimulus(study, clocks) {
  if (!clocks.length) return study.baseline;
  return study.reference + ' burst ' + clocks.length + ' ' + clocks.join(' ');
}
