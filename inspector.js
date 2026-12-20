"use strict";

(() => {
  const $ = id => document.getElementById(id);
  const runs = window.ARRAYSCOPE_RUNS;
  if (runs?.length !== 32 || runs.some(r => !r.trace.length)) {
    $("error").hidden = false;
    $("error").textContent = "Missing traces. Keep all four examples/runs-*.js files with the viewer.";
    return;
  }
  const names = {row:"Row", snake:"Snake", col:"Column", optimal:"Optimal"};
  const phase = {
    loadA:["Load A","var(--a)"], loadB:["Load B","var(--b)"],
    mac:["MAC","var(--lime)"], stall:["Stall","var(--warn)"], store:["Store","#819ab8"]
  };
  const shape = r => r.m+" × "+r.k+"  ·  "+r.k+" × "+r.n;
  const dim = r => r.m+" × "+r.n;
  const use = r => (100*r.stats.macs/(r.stats.cycles*r.size*r.size)).toFixed(1)+"%";
  const pct = (x,y) => (100*(1-x/y)).toFixed(1)+"%";
  const pressed = (e,b) => e.setAttribute("aria-pressed",String(b));
  const number = n => n < 0 ? "−"+(-n) : String(n);
  const text = (id,value) => { $(id).textContent = value; };
  const range = (n,fn) => Array.from({length:n},(_,i) => fn(i)).join("");

  let run, frames, current, probe, timer = null;
  const inputNames = ["a","b"];
  const wires = '<i class="wire x"></i><i class="wire y"></i>';

  // Reconstruct holds directly from trace samples. A tile starts with fresh accumulators.
  function indexFrames(r) {
    let tile = -1, state;
    return r.trace.map(f => {
      if (f.tile !== tile) {
        tile=f.tile;
        state=Array(r.size*r.size).fill(null);
      }
      state=f.cells.map((v,i) => v || state[i]);
      return state;
    });
  }

  function setupBoard() {
    const p=run.size;
    const axis=(id,n,dir) => '<div id="'+id+n+'" class="input '+dir+'"><small>'+id.toUpperCase()+n+'</small><span></span></div>';
    $("board").style.setProperty("--p",p);
    $("board").innerHTML='<div class="origin">PE</div>'+range(p,c=>axis("b",c,"y"))+
      range(p,r=>axis("a",r,"x")+range(p,c=>
        '<button class="pe" data-pe="'+(r*p+c)+'">'+wires+'<small>'+r+','+c+
        '<i></i></small><span class="sum"></span><span class="op"></span></button>'));
    $("map").style.gridTemplateColumns="repeat("+Math.ceil(run.n/p)+",1fr)";
    $("map").innerHTML=run.tiles.map((t,j)=>
      '<button data-tile="'+j+'" style="grid-row:'+(t.i/p+1)+';grid-column:'+(t.j/p+1)+
      '" aria-label="Tile '+(j+1)+' at row '+t.i+', column '+t.j+'">'+(j+1)+'</button>').join("");
    text("hardware",p+"×"+p+" PE  /  "+run.bandwidth+" B per cycle");
  }

  function setupTrack() {
    const counts={}, seq=[];
    for (const f of run.trace) {
      counts[f.phase]=(counts[f.phase]||0)+1;
      let segment=seq[seq.length-1];
      if (!segment || segment.phase!==f.phase || segment.tile!==f.tile) {
        segment={phase:f.phase, tile:f.tile, clocks:0, boundary:!segment||segment.tile!==f.tile};
        seq.push(segment);
      }
      ++segment.clocks;
    }
    $("track").innerHTML=seq.map(s=>'<span class="'+(s.boundary?"boundary":"")+
      '" style="flex:'+s.clocks+';background:'+phase[s.phase][1]+'"></span>').join("");
    $("phases").innerHTML=Object.entries(phase).map(([key,[label,color]])=>
      '<span style="--color:'+color+'">'+label+' '+(counts[key]||0)+'</span>').join("");
    $("seek").max=run.trace.length-1;
    text("last","/ "+(run.trace.length-1));
  }

  function compare() {
    const group=runs.filter(r=>shape(r)===shape(run) && r.stalls===run.stalls && r.cache===run.cache);
    const byOrder=key=>group.find(r=>r.order===key);
    const worst=Math.max(...group.map(r=>r.stats.cycles));
    $("costs").innerHTML=Object.keys(names).map(key=>{
      const r=byOrder(key), s=r.stats;
      return '<button data-order="'+key+'" aria-pressed="'+(r===run)+'" class="cost-row" style="--bar:'+
        (100*s.cycles/worst)+'%"><span>'+names[key]+'</span><span>'+s.cycles+'</span><span>'+
        s.read_bytes+' B</span><span>'+use(r)+'</span></button>';
    }).join("");
    text("cost-unit",run.stats.macs+" MACs");
    const a=byOrder("row").stats, b=byOrder("optimal").stats;
    const best=["row","snake","col"].filter(key=>byOrder(key).stats.cycles===b.cycles);
    const note=best.length?best.map(key=>names[key]).join(" and ")+" match"+(best.length===1?"es":"")+" the minimum cycle count.":
      "No fixed order reaches the minimum. Snake and Optimal have "+b.misses+" misses each, with different panel sizes.";
    text("finding","Optimal vs. row saves "+(a.read_bytes-b.read_bytes)+" input bytes and "+
      (a.cycles-b.cycles)+" cycles ("+pct(b.cycles,a.cycles)+"). "+note);
  }

  function drawCells(f,t) {
    const p=run.size;
    let active=0;
    $("board").querySelectorAll(".pe").forEach((el,i)=>{
      const r=Math.floor(i/p), c=i%p, v=f.cells[i];
      const outside=r>=t.h || c>=t.w;
      if (v) active++;
      el.disabled=outside;
      el.classList.toggle("active",!!v);
      el.classList.toggle("mask",outside);
      pressed(el,i===probe);
      const sum=outside?"":number(frames[current][i]?.[3]??0);
      el.querySelector(".sum").textContent=sum;
      el.querySelector(".op").textContent=v ? number(v[1])+" × "+number(v[2]) : "·";
      el.setAttribute("aria-label","PE "+r+", "+c+(outside?" outside tile":", accumulator "+sum));
    });
    inputNames.forEach((name,j)=>{
      for(let n=0;n<p;n++){
        const sample=f.cells[j===0?n*p:n];
        const el=$(name+n);
        el.classList.toggle("empty",!sample);
        el.querySelector("span").textContent=sample?number(sample[j+1]):"–";
      }
    });
    text("active",active+" / "+(p*p)+" active");
  }

  function inspectPE(f,t) {
    const r=Math.floor(probe/run.size), c=probe%run.size;
    const i=t.i+r,j=t.j+c;
    const held=frames[current][probe], done=held?held[0]+1:0, cell=f.cells[probe];
    text("coord","PE ["+r+", "+c+"]");
    text("target","C["+i+", "+j+"]");
    text("depth",done+" / "+run.k+" MACs");
    $("steps").innerHTML=range(run.k,n=>'<span class="'+(n<done?"done":"")+'"></span>');
    if (cell) {
      const [q,a,b,sum]=cell;
      $("eq").innerHTML=number(sum-a*b)+' + <span class="a">'+number(a)+'</span> × <span class="b">'+
        number(b)+'</span> = <strong>'+number(sum)+'</strong>';
      text("sample","A["+i+", "+q+"] meets B["+q+", "+j+"] at step "+f.step+". "+
        (done===run.k?"Final product added.":"The sum stays in this cell."));
    } else {
      text("eq","Sum  "+number(held?.[3]??0));
      const reason={
        stall:"Stalled before step "+f.step+". All cells hold their state.",
        store:"Writing completed output tile to memory.",
        mac:done?"This cell has completed its dot product.":"Operands have not reached this cell yet."
      };
      text("sample",reason[f.phase]||"Loading an input panel before the first multiply.");
    }
  }

  function render() {
    const f=run.trace[current], t=run.tiles[f.tile];
    if (Math.floor(probe/run.size)>=t.h || probe%run.size>=t.w) probe=0;
    drawCells(f,t);
    inspectPE(f,t);
    text("tile-num","Tile "+(f.tile+1)+" / "+run.tiles.length);
    $("map").querySelectorAll("button").forEach((el,i)=>{
      pressed(el,i===f.tile);
      el.classList.toggle("past",i<f.tile);
    });
    text("extent","C "+dim(run)+" · "+t.h+"×"+t.w+" tile");
    for (const k of inputNames) {
      const hit=t[k+"_hit"], el=$("hit-"+k);
      el.textContent=hit?"Hit":"Miss";
      el.classList.toggle("hit",hit);
    }
    text("tick",current);
    text("phase",phase[f.phase][0]+(f.phase==="mac"?" · step "+f.step:""));
    $("phase").style.color=phase[f.phase][1];
    $("seek").value=current;
    $("seek").setAttribute("aria-valuetext","Cycle "+current+", tile "+(f.tile+1)+", "+phase[f.phase][0]);
    $("prev").disabled=current===0;
    $("next").disabled=current===run.trace.length-1;
  }

  function stop() {
    clearInterval(timer);
    timer=null;
    $("app").classList.remove("moving");
    $("play").setAttribute("aria-label","Play");
  }
  function seek(n) {
    stop();
    current=Math.min(run.trace.length-1,Math.max(0,n));
    render();
  }
  function play() {
    if (timer!==null) { stop();return; }
    if (current===run.trace.length-1) seek(0);
    const delay=1000/Number($("speed").value);
    $("app").style.setProperty("--duration",delay+"ms");
    $("app").classList.add("moving");
    $("play").setAttribute("aria-label","Pause");
    timer=setInterval(()=>{
      current++;
      render();
      if (current===run.trace.length-1) stop();
    },delay);
  }

  // Preserve the focused output tile and compute step when switching schedule.
  function change(order,stalls) {
    const f=run?.trace[current], t=run?.tiles[f?.tile];
    run=runs.find(r=>r.order===order && r.stalls===stalls && r.cache===Number($("capacity").value) && shape(r)===$("shape").value);
    frames=indexFrames(run);
    const p=run.size;
    const tile=t?Math.max(0,run.tiles.findIndex(x=>x.i===t.i && x.j===t.j)):0;
    const dest=run.tiles[tile];
    const step=Math.min(dest.h+dest.w+run.k-3, f?.step>=0?f.step:Math.min(run.k-1,p+1));
    const frame=run.trace.find(x=>x.tile===tile && x.phase==="mac" && x.step===step);
    if(probe===undefined) probe=p+1;
    $("stalls").setAttribute("aria-checked",String(stalls));
    $("order").querySelectorAll("button").forEach(el=>pressed(el,el.dataset.order===order));
    setupBoard(); setupTrack(); compare();
    seek(frame.cycle);
  }

  for (const s of new Set(runs.map(shape))) $("shape").add(new Option(s,s));
  $("capacity").onchange=()=>change(run.order,run.stalls);
  $("shape").onchange=()=>change(run.order,run.stalls);
  $("stalls").onclick=()=>change(run.order,!run.stalls);
  $("app").onclick=e=>{
    const el=e.target.closest("button");
    if (!el || el.disabled) return;
    const {order,pe,tile}=el.dataset;
    if (order) {
      const isCost=el.closest("#costs");
      change(order,run.stalls);
      if (isCost) $("costs").querySelector('[data-order="'+order+'"]').focus({preventScroll:true});
    }
    if (pe!==undefined) { probe=Number(pe);render(); }
    if (tile!==undefined) seek(run.trace.find(x=>x.tile===Number(tile)&&x.phase==="mac").cycle);
  };
  $("prev").onclick=()=>seek(current-1);
  $("next").onclick=()=>seek(current+1);
  $("play").onclick=play;
  $("speed").onchange=()=>{ if(timer!==null) {stop();play();} };
  $("seek").oninput=e=>seek(Number(e.target.value));
  document.addEventListener("keydown",e=>{
    if (e.altKey || e.ctrlKey || e.metaKey || e.target.closest("input,select,summary")) return;
    if (e.key==="ArrowLeft") seek(current-1);
    else if (e.key==="ArrowRight") seek(current+1);
    else if (e.key===" " && !e.target.closest("button")) play();
    else return;
    e.preventDefault();
  });
  $("app").hidden=false;
  change(runs[0].order,runs[0].stalls);
})();
