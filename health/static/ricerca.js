(() => {
  const get = id => document.getElementById(id);
  const detail = get('research-detail');
  const countryNames = {Italy:'Italia', France:'Francia', Germany:'Germania', Spain:'Spagna', Netherlands:'Paesi Bassi', Belgium:'Belgio'};
  const phases = {EARLY_PHASE1:'Fase iniziale', PHASE1:'Fase 1', PHASE2:'Fase 2', PHASE3:'Fase 3', PHASE4:'Fase 4'};
  const statusLabels = {RECRUITING:'In reclutamento', NOT_YET_RECRUITING:'Reclutamento previsto', ACTIVE_NOT_RECRUITING:'Attivo senza reclutamento', COMPLETED:'Completato', TERMINATED:'Terminato', SUSPENDED:'Sospeso', WITHDRAWN:'Ritirato', ENROLLING_BY_INVITATION:'Per invito'};
  const active = s => ['RECRUITING','ACTIVE_NOT_RECRUITING','NOT_YET_RECRUITING','ENROLLING_BY_INVITATION'].includes(s.stato);
  const started = study => ['RECRUITING', 'ACTIVE_NOT_RECRUITING', 'ENROLLING_BY_INVITATION', 'COMPLETED', 'SUSPENDED', 'TERMINATED'].includes(study.stato);
  const upper = s => s[0].toLocaleUpperCase('it-IT')+s.slice(1);
  const normalize = s => s.normalize('NFD').replace(/\p{Diacritic}/gu,'').toLowerCase().trim();
  const node = (tag, text, cls) => {const e=document.createElement(tag); if (text !== undefined) e.textContent=text; if (cls) e.className=cls; return e;};
  const time = source => source?.date?.length === 10 ? new Intl.DateTimeFormat('it-IT',{dateStyle:'long',timeZone:'UTC'}).format(new Date(source.date+'T00:00:00Z')) : source?.date || 'Data non indicata';
  let registry;
  function evidence(study) {
    const item = node('li');
    const link = node('a',study.id+' ↗'); link.href='https://clinicaltrials.gov/study/'+encodeURIComponent(study.id);
    item.append(link,node('p',[study.fasi.map(p => phases[p]).filter(Boolean).join(' / '), statusLabels[study.stato] || study.stato, study.condizioni.join(', ')].filter(Boolean).join(' · ')));
    if (study.completamento?.date) item.append(node('p',`Completamento primario ${study.completamento.type === 'ESTIMATED' ? 'stimato' : 'registrato'} · ${time(study.completamento)}`,'path-fine'));
    const sites = [...new Set(study.sedi.filter(([country]) => country==='Italy').map(([,city]) => city).filter(Boolean))];
    if (sites.length) item.append(node('p','Sedi italiane registrate · '+sites.join(', '),'path-fine'));
    return item;
  }
  function draw(record, results) {
    const name=upper(record.nome), studies=record.studi, ongoing=studies.filter(active);
    get('research-name').textContent=get('research-crumb').textContent=name;
    get('research-area').textContent=record.area;
    get('research-heading').textContent=ongoing.length ? `Ricerca clinica · ${ongoing.length} studi attivi nell’estratto` : 'Studi documentati nel registro';
    get('research-source').textContent=`ClinicalTrials.gov · consultato il ${time({date:registry.consultato_il.slice(0,10)})} · ${studies.length} studi interventistici selezionati.`;
    get('research-selection').replaceChildren(...results.map(molecule => {
      const a=node('a',upper(molecule.nome)); a.href='#'+molecule.nome;
      if (molecule===record) a.setAttribute('aria-current','page');
      a.onclick=event=>{event.preventDefault(); history.replaceState(null,'','#'+molecule.nome); draw(molecule,results);};
      return a;
    }));
    const legend=node('h3',name); get('research-card-head').replaceChildren(legend,node('span',record.area,'path-badge'));
    const panel=get('research-evidence'); panel.hidden=true;
    const kinds=Object.entries(phases);
    const current=kinds.findLastIndex(([phase])=>ongoing.some(study=>started(study)&&study.fasi.includes(phase)));
    const reached=kinds.findLastIndex(([phase])=>studies.some(study=>started(study)&&study.fasi.includes(phase)));
    const steps=get('research-stages');
    steps.replaceChildren(...kinds.map(([phase,label],index)=>{
      const item=node('li',undefined,'path-stage');
      const matched=studies.filter(study=>study.fasi.includes(phase));
      const documented=matched.some(started);
      const inferred=!documented && index<reached;
      item.dataset.state=index===current?'current':documented?'complete':inferred?'inferred':'unknown';
      if (index===current) item.setAttribute('aria-current','step');
      if (index<reached) item.dataset.joined='';
      const button=node('button'); button.type='button'; button.setAttribute('aria-expanded','false'); button.setAttribute('aria-controls',panel.id);
      const mark=node('span',documented||inferred?'✓':String(index+1),'path-stage-mark');
      mark.setAttribute('aria-hidden','true');
      button.append(mark,node('span',label));
      if(inferred) button.setAttribute('aria-label', label + ' · passaggio dedotto');
      button.onclick=()=>{
        const wasOpen=button.getAttribute('aria-expanded')==='true';
        steps.querySelector('[aria-expanded="true"]')?.setAttribute('aria-expanded','false');
        panel.hidden=wasOpen;
        if(wasOpen)return;
        button.setAttribute('aria-expanded','true');
        const list=node('ul'); list.append(...matched.map(evidence));
        panel.replaceChildren(node('strong',label));
        if(inferred) panel.append(node('p','Passaggio dedotto dalla fase più avanzata raggiunta.'));
        panel.append(matched.length?list:node('p','Nessuno studio di questa fase nell’estratto.'));
      };
      item.append(button); return item;
    }));
    const starts = studies.flatMap(row=>row.inizio?.date?[row.inizio.date]:[]).sort();
    const estimates = ongoing.flatMap(row=>row.completamento?.type==='ESTIMATED' && row.completamento.date && row.completamento.date>=registry.consultato_il.slice(0,10)?[row.completamento.date]:[]).sort();
    const chronology=[['Primo studio nell’estratto',time({date:starts[0]})],['Consultazione del registro',time({date:registry.consultato_il.slice(0,10)})],['Prossimo completamento primario stimato',time({date:estimates[0]})]];
    get('research-dates').replaceChildren(...chronology.map(([label,caption],i)=>{const li=node('li',undefined,'path-date'); if(i===0){li.dataset.state='complete';li.dataset.joined='';} if(i===1)li.setAttribute('aria-current','step'); li.append(node('strong',label),node('span',caption));return li;}));
    const bars=Object.entries(countryNames).map(([country,label])=>[label,studies.filter(s=>s.stato==='RECRUITING'&&s.sedi.some(([place,,status])=>place===country&&status==='RECRUITING')).length]);
    const max=Math.max(1,...bars.map(([,v])=>v));
    get('research-bars').replaceChildren(...bars.map(([label,v])=>{ const row=node('li'),bar=node('meter');bar.min=0;bar.max=max;bar.value=v;bar.setAttribute('aria-hidden','true');row.append(node('span',label),node('strong',String(v)),bar);return row;}));
    get('research-studies').replaceChildren(...studies.map(evidence));
    detail.hidden=false;
  }
  function search(query, wanted) {
    const words=normalize(query).split(/\s+/).filter(Boolean);
    const matches=registry.molecole.filter(row=>words.every(word=>normalize([row.nome,row.area,...row.alias,...row.studi.flatMap(s=>s.condizioni)].join(' ')).includes(word)));
    get('research-status').textContent=matches.length ? `${matches.length} ${matches.length===1?'molecola':'molecole'} nella selezione.` : 'Nessuna corrispondenza nella selezione del progetto. Puoi approfondire direttamente sul registro.';
    if(matches.length) draw(matches.find(row=>row.nome===wanted)||matches[0], matches);
    else detail.hidden=true;
  }
  get('research-form').onsubmit=event=>{event.preventDefault();if(registry)search(get('research-query').value);};
  fetch('/static/sviluppo-studi.json').then(response=>{
    if(!response.ok)throw Error();
    return response.json();
  }).then(data=>{
    registry=data;
    const fragment=location.hash.slice(1);
    const sharedQuery=new URLSearchParams(fragment).get('q');
    const query=sharedQuery?.length<=100 ? sharedQuery : '';
    get('research-query').value=query;
    search(query,fragment);
  }).catch(()=>{get('research-status').textContent='La selezione degli studi è momentaneamente indisponibile.';});
})();
