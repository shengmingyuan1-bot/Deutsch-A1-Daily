const assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs'),path=require('node:path');
let now=new Date(2026,11,1,23,59,58).getTime();
class Clock extends Date{constructor(...args){super(...(args.length?args:[now]))}static now(){return now}}
const events={},state={actualSeconds:{},activity:{},reviews:{},known:{},attempts:{},scores:{}};
let saves=0;
const context={Date:Clock,Math,state,timerId:null,timerSeconds:0,timerStart:0,setInterval:()=>7,clearInterval(){},
  document:{hidden:false,addEventListener:(name,fn)=>events[name]=fn,getElementById:()=>null},window:{addEventListener(){}},
  save:()=>saves++,render(){},speak(){},day:()=>0,section:'listen',stat:()=>''};
vm.createContext(context);vm.runInContext(fs.readFileSync(path.join(__dirname,'../web/metrics.js'),'utf8'),context);
context.toggleTimer();now+=5000;context.captureTimer();
assert.equal(Object.values(state.actualSeconds['2026-12-01'])[0],2,'timer splits at local midnight');
assert.equal(Object.values(state.actualSeconds['2026-12-02'])[0],3);
now+=4000;context.document.hidden=true;events.visibilitychange();
assert.equal(context.timerId,null,'backgrounding pauses the timer');assert.equal(context.actualSeconds(),9);
now+=3600000;context.captureTimer();assert.equal(context.actualSeconds(),9,'background time is not counted');
context.reviewWord('0-0',true);now+=1;context.reviewWord('0-0',false);
assert.equal(Object.keys(state.reviews['0-0']).length,2);assert.equal(state.known['0-0'],false);
context.recordAttempt('0-listen',1,true);assert.equal(Object.keys(state.attempts).length,1);assert.equal(Object.values(state.scores)[0].score,100);
assert.equal(context.streak(),2);assert.ok(saves>=4);
console.log('PASS: midnight time split, background pause, durable seconds, review history, question scores, consecutive days.');
