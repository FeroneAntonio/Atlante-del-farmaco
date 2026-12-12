const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');const vm=require('node:vm');
const source=fs.readFileSync(process.env.HEALTH_WORKSPACE_JS||require('node:path').join(__dirname,'../health/static/assistant-widget.js'),'utf8');
const core=source.slice(source.indexOf('let currentAudio ='),source.indexOf('function playAnswer('));
const play=source.slice(source.indexOf('function playAnswer('),source.indexOf('function monitorSpeech('));
function fixture(options={}){
 const calls=[];let playCalls=0;const revoked=[];
 class Element{
  constructor(tag,text=''){this.tag=tag;this.textContent=text;this.children=[];this.ended=false;this.currentTime=12;}
  setAttribute(){} append(...items){for(const item of items){item.parent=this;this.children.push(item);}}
  remove(){if(this.parent)this.parent.children=this.parent.children.filter(x=>x!==this);this.parent=null;}
  pause(){this.paused=true;}
  async play(){playCalls++;if(options.denyAutoplay&&playCalls===1){const e=new Error('gesture required');e.name='NotAllowedError';throw e;}}
 }
 const response=(status=200,detail='')=>({status,ok:status===200,headers:{get:()=>options.contentType||'audio/wav'},json:async()=>({detail}),blob:async()=>({synthetic:true})});
 const context={AbortController,state:{accountVersion:1,assistantVersion:1},widget:{open:true},document:{createElement:tag=>new Element(tag)},el:(tag,text)=>new Element(tag,text),button:(text,action)=>Object.assign(new Element('button',text),{click:action}),csrf:()=>'',URL:{createObjectURL:()=> 'blob:synthetic',revokeObjectURL:u=>revoked.push(u)},
  api:async(path,method,body)=>{calls.push({api:path,body});if(options.unauthenticated&&path.endsWith('/me'))throw Error('Accedi per ascoltare');return options.refreshed||{answer:'same answer',speech_ticket:'fresh-ticket'};},
  fetch:async(path,body)=>{calls.push({fetch:path,body:JSON.parse(body.body),signal:body.signal});if(options.deferred)return options.deferred;if(options.expired&&calls.filter(x=>x.fetch).length===1)return response(422,'Risposta vocale scaduta.');return response(options.status||200,options.detail);}
 };
 vm.createContext(context);vm.runInContext(core+play+';globalThis.voiceTest={playAnswer,stopPlayback};',context);
 const target=new Element('article');context.voiceTest.playAnswer('old-ticket',target,{text:'question',allow_external_fallback:true},'same answer');
 return {context,target,button:target.children[0],status:target.children[1],calls,revoked,response,get playCalls(){return playCalls;}};
}
test('blocked autoplay leaves playable controls with clear next step',async()=>{const f=fixture({denyAutoplay:true});await f.button.click();assert.match(f.status.textContent,/premi ▶/);assert.equal(f.target.children.filter(x=>x.tag==='audio').length,1);assert.equal(f.button.disabled,false);});
test('replay after ended reuses audio and consumes no new request',async()=>{const f=fixture();await f.button.click();const audio=f.target.children.find(x=>x.tag==='audio');audio.ended=true;await f.button.click();assert.equal(f.calls.filter(x=>x.fetch).length,1);assert.equal(f.playCalls,2);assert.equal(audio.currentTime,0);assert.equal(f.revoked.length,0);});
test('expired ticket re-queries locally and retries once for identical answer',async()=>{const f=fixture({expired:true});await f.button.click();const requests=f.calls.filter(x=>x.fetch);assert.equal(requests.length,2);assert.equal(requests[1].body.ticket,'fresh-ticket');assert.equal(f.calls.find(x=>x.api==='/api/assistant/ask').body.allow_external_fallback,false);assert.equal(f.playCalls,1);});
test('changed answer after expiration is never read as the old displayed answer',async()=>{const f=fixture({expired:true,refreshed:{answer:'new data',speech_ticket:'fresh-ticket'}});await f.button.click();assert.equal(f.calls.filter(x=>x.fetch).length,1);assert.equal(f.playCalls,0);assert.match(f.status.textContent,/risposta è cambiata/);});
test('expired account shows local error without requesting speech',async()=>{const f=fixture({unauthenticated:true});await f.button.click();assert.equal(f.calls.filter(x=>x.fetch).length,0);assert.match(f.status.textContent,/Accedi/);assert.equal(f.button.disabled,false);});
test('busy service error remains visible and allows retry',async()=>{const f=fixture({status:429,detail:'Servizio voce occupato. Riprova tra poco.'});await f.button.click();assert.match(f.status.textContent,/occupato/);assert.equal(f.button.disabled,false);});
test('non-audio response is not passed to media player',async()=>{const f=fixture({contentType:'text/html'});await f.button.click();assert.equal(f.playCalls,0);assert.match(f.status.textContent,/audio valido/);});
test('navigating away aborts and discards late voice response',async()=>{let resolve;const deferred=new Promise(r=>resolve=r);const f=fixture({deferred});const started=f.button.click();await new Promise(r=>setImmediate(r));f.context.widget.open=false;f.context.voiceTest.stopPlayback();resolve(f.response());await started;assert.equal(f.calls.find(x=>x.fetch).signal.aborted,true);assert.equal(f.playCalls,0);assert.equal(f.target.children.filter(x=>x.tag==='audio').length,0);});
test('new question discards late voice response',async()=>{let resolve;const deferred=new Promise(r=>resolve=r);const f=fixture({deferred});const started=f.button.click();await new Promise(r=>setImmediate(r));f.context.state.assistantVersion++;f.context.voiceTest.stopPlayback();resolve(f.response());await started;assert.equal(f.playCalls,0);});
test('stop removes dead controls and releases the blob',async()=>{const f=fixture();await f.button.click();f.context.voiceTest.stopPlayback();assert.equal(f.target.children.filter(x=>x.tag==='audio').length,0);assert.deepEqual(f.revoked,['blob:synthetic']);});
