// The browser uses only the reset time and lookup row from each prefix.
// For the fixed one-byte example, a read ordinal uniquely names a byte.
function retry(pattern,index,fault,mode){
  const [reset,addr]=study.data[pattern].starts[index];
  const r=Math.floor(index/10),w=Math.floor(index/5)%2,k=index%5;
  const start=reset+1+study.waits[addr],trace=[];
  let next=0,denied=-1,release=-1,both=0,conflicts=0,grants=0;
  let need=0,held=false;
  for(const [tile,[missing,span,output]] of study.tiles.entries()){
    need+=missing;
    let compute=span,writes=output;
    const limit=need+(study.caps[addr][tile]||0);
    while(next<need||compute||writes||held){
      if(trace.length>1024)throw Error('retry did not finish');
      const t=start+trace.length;
      const phase=next<need?'load':compute?'mesh':writes?'store':'drain';
      const store=phase==='store'&&(mode!=='shared'||!held);
      const canIssue=phase==='mesh'||(store&&mode!=='shared');
      const valid=held||next<need||(canIssue&&next<limit);
      const write=store&&(t+w)%2===1;
      const eligible=valid&&pattern[(t+r)%pattern.length]==='1';
      const conflict=mode==='priority'&&eligible&&write;
      const drop=eligible&&!conflict&&next===fault&&denied<0;
      const read=eligible&&!conflict&&!drop;
      const input=valid?next:-1;
      const status=!valid?'idle':conflict?'lost':drop?'deny':read?'go':'hold';
      trace.push({t,tile,phase:store?'store':phase==='store'?'drain':phase,
                  input,status,output:store?output-writes:-1,write});
      if(drop)denied=t;
      if(conflict)conflicts++;
      if(read){
        if(next===fault)release=t;
        next++;
        if(store)grants++;
        if(write)both++;
      }
      held=valid&&!read;
      if(phase==='mesh')compute--;
      if(write)writes--;
    }
  }
  const first=start+trace.length;
  const end=first+(4-(first+k)%5)+1;
  if(next!==study.labels.length||(fault>=0&&release<=denied))throw Error('missing transfer');
  const record=[end,denied,release,both];
  if(mode==='priority')record.push(conflicts,grants);
  return {start,trace,record};
}
