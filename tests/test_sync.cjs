/* Two independent browser storage/runtime contexts against one mocked API. */
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const source=fs.readFileSync(require('node:path').join(__dirname,'../web/storage.js'),'utf8');
const copy=x=>JSON.parse(JSON.stringify(x));
function node(){return {children:[],dataset:{},hidden:false,append(...x){this.children.push(...x)},after(){},replaceChildren(...x){this.children=x},setAttribute(){},matches(){return false}};}
function browser(server,saved=new Map(),blocked=false){
  const main=node(),header=node(),document={hidden:false,activeElement:null,createElement:node,querySelector:()=>header,getElementById:()=>main,addEventListener(){}};
  const context={window:{addEventListener(){}},document,localStorage:{getItem:k=>{if(blocked)throw Error('blocked');return saved.get(k)||null},setItem:(k,v)=>{if(blocked)throw Error('blocked');saved.set(k,v)}},
    fetch:(...x)=>server.fetch(...x),AbortController,setTimeout,clearTimeout,setInterval:()=>0,clearInterval(){},console};
  vm.createContext(context);vm.runInContext(source,context);const api=context.window.StudySync;
  let state=api.initialState();const result={api,saved,get state(){return state},set state(v){state=v}};
  result.start=()=>api.init({getState:()=>state,setState:v=>state=v,onChange(){},onLocalStorage(){}});return result;
}
function backend(){return {revision:0,state:null,posts:0,fail:false,onPost:null,async fetch(url,options={}){
  if(this.fail){this.fail=false;throw Error('network down')}
  if(options.method==='POST'){
    this.posts++;const body=JSON.parse(options.body);
    if(url.endsWith('import'))throw Error('unexpected legacy import');
    if(body.revision!==this.revision)return {ok:false,status:409,json:async()=>({revision:this.revision,state:copy(this.state),serverId:'test'})};
    this.state=copy(body.state);this.revision++;
    if(this.onPost){const action=this.onPost;this.onPost=null;action()}
  }
  const data={revision:this.revision,state:copy(this.state),serverId:'test'};
  return {ok:true,status:200,json:async()=>copy(data)};
}};}
(async()=>{
  const server=backend(),a=browser(server),b=browser(server);
  await a.start();await b.start();assert.equal(server.posts,0,'fresh phones do not POST empty state');
  a.state.known['0-0']=true;a.api.save();assert.equal(await a.api.flush(),true);
  b.state.known['0-1']=true;b.api.save();assert.equal(await b.api.flush(),true);
  assert.deepEqual(server.state.known,{'0-0':true,'0-1':true},'disjoint simultaneous changes merge');
  await a.api.refresh();assert.equal(a.state.known['0-1'],true,'polling reads other browser updates');
  a.state.drafts.essay0='Version A';a.api.save();await a.api.flush();
  b.state.drafts.essay0='Version B';b.api.save();assert.equal(await b.api.flush(),false);
  assert.equal(b.api.meta().conflicts.length,1);assert.equal(server.state.drafts.essay0,'Version A');
  assert.equal(b.state.drafts.essay0,'Version B','conflicting local draft remains recoverable');
  b.state.drafts.essay0='Version B edited during conflict';b.api.save();
  const saved=b.saved;b.api.stop();
  const recovered=browser(server,saved);await recovered.start();
  assert.equal(recovered.api.meta().conflicts.length,1,'reload preserves unresolved conflict');recovered.api.stop();
  assert.equal(recovered.state.drafts.essay0,'Version B edited during conflict');
  assert.equal(recovered.api.meta().conflicts[0].local,'Version B edited during conflict');
  server.fail=true;a.state.known['1-0']=true;a.api.save();assert.equal(await a.api.flush(),false);
  assert.equal(JSON.parse(a.saved.get('deutsch-a1-daily-public-demo-v1-sync-v2')).dirty,true,'failed save retains durable outbox');
  assert.equal(await a.api.flush(),true);assert.equal(server.state.known['1-0'],true,'retry saves pending change');
  a.state.drafts.essay1='first';a.api.save();server.onPost=()=>{a.state.drafts.essay1='typed while saving';a.api.save()};
  await a.api.flush();assert.equal(server.state.drafts.essay1,'typed while saving','in-flight typing is not lost');
  a.api.stop();
  const restricted=browser(server,new Map(),true);assert.equal(await restricted.start(),true,'blocked localStorage does not prevent SQLite loading');restricted.api.stop();
  const base={answers:{q:1},wrong:{q:{section:'listen'}}};
  const merged=a.api.merge(base,{answers:{q:0},wrong:{}},{answers:{q:1},wrong:{q:{section:'listen'}},known:{x:true}});
  assert.equal(merged.value.answers.q,0);assert.equal(Object.hasOwn(merged.value.wrong,'q'),false);assert.equal(merged.value.known.x,true);
  console.log('PASS: empty phone, disjoint updates, polling, same-field conflicts, reload recovery, failed save/retry, in-flight typing, restricted storage, deletion merge.');
})().catch(error=>{console.error(error);process.exitCode=1});
