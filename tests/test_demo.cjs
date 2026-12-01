/* Exercise every planner day/view and confirm speech controls cannot fetch text. */
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
const base=path.join(__dirname,'../web');
const element=()=>({textContent:'',innerHTML:'',value:'',classList:{add(){},remove(){}},dataset:{}});
const elements=new Map();let requests=0;
const context={console,Date,Math,URL,Blob,setTimeout:()=>0,clearTimeout(){},setInterval:()=>0,clearInterval(){},
  document:{addEventListener(){},querySelectorAll:()=>[],getElementById:id=>{if(!elements.has(id))elements.set(id,element());return elements.get(id)},hidden:false},
  window:{addEventListener(){},scrollTo(){}},localStorage:{getItem:()=>null,setItem(){}},
  fetch(){requests++;throw Error('No network during demo render/speech tests')},AbortController};
vm.createContext(context);
for(const name of ['storage.js','learning-data.js','voice.js','metrics.js','app.js']){
  let source=fs.readFileSync(path.join(base,name),'utf8');
  if(name==='app.js')source=source.replace(/startStudyDatabase\(\);\s*$/,'');
  vm.runInContext(source,context);
  if(name==='storage.js')vm.runInContext('const StudySync=window.StudySync;',context);
}
vm.runInContext(`
  if(topics.length!==1||essays.length!==1||vocabTotal!==6)throw Error('Wrong demo content counts');
  if(state.contentPackId!==DATA.packId)throw Error('Storage pack mismatch');
  for(let d=0;d<28;d++){
    state.day=d;essayIndex=essayForDay();
    const views=[home(),plan(),vocab(),essayPage(),progress(),resources()];
    for(const part of ['grammar','listen','read','oral']){section=part;views.push(exam());}
    for(const html of views){if(!html||html.includes('undefined'))throw Error('Invalid rendered view on day '+d);}
  }
  state.wrong.bad={day:'alert(12345)',section:"');alert(12345);//"};
  if(progress().includes('alert(12345)'))throw Error('Imported review data reached an inline event handler');
  state.wrong={};
  playListening();speak('Example text');
  if(!document.getElementById('audioStatus').textContent.includes('关闭'))throw Error('Missing disabled status');
`,context);
assert.equal(requests,0,'Rendering and disabled speech do not perform network requests');
(async()=>{
  await assert.rejects(()=>context.window.StudySync.importData({days:{},known:{},drafts:{}},false),/题库|记录|公开|个人/);
  console.log('PASS: 28 days × 10 views; separate pack; foreign import rejected; disabled speech makes no request');
})().catch(error=>{console.error(error);process.exitCode=1});
