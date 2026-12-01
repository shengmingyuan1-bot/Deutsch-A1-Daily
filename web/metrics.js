/* Additional metrics use stable original question/word IDs and unique event IDs. */
const metricSession=Date.now().toString(36)+'-'+Math.random().toString(36).slice(2);
const eventId=()=>metricSession+'-'+Date.now().toString(36)+'-'+Math.random().toString(36).slice(2,7);
function localDate(date=new Date()){return `${date.getFullYear()}-${String(date.getMonth()+1).padStart(2,'0')}-${String(date.getDate()).padStart(2,'0')}`;}
function recordActivity(){state.activity[localDate()]=true;}
function reviewWord(id,mastered){
  state.known[id]=mastered;
  const events=state.reviews[id]||={};events[eventId()]=new Date().toISOString();
  recordActivity();save();
}
function replayWord(id,text){const events=state.reviews[id]||={};events[eventId()]=new Date().toISOString();recordActivity();save();speak(text);}
function recordAttempt(id,choice,correct){
  const event=eventId();
  state.attempts[event]={questionId:id,choice,correct,day:day(),section,at:new Date().toISOString()};
  state.scores[event]={questionId:id,score:correct?100:0,total:1,correct:correct?1:0,at:new Date().toISOString()};
  recordActivity();
}
function actualSeconds(){return Object.values(state.actualSeconds).reduce((sum,sessions)=>sum+Object.values(sessions).reduce((a,b)=>a+b,0),0);}
function streak(){
  const date=new Date();let count=0;
  if(!state.activity[localDate(date)])date.setDate(date.getDate()-1);
  while(state.activity[localDate(date)]){count++;date.setDate(date.getDate()-1);}
  return count;
}
let timerTickAt=0;
function captureTimer(){
  if(!timerId)return;
  const now=Date.now(),elapsed=Math.floor((now-timerTickAt)/1000);
  if(elapsed<=0)return;
  timerSeconds+=elapsed;
  let cursor=timerTickAt,remaining=elapsed;
  while(remaining>0){
    const start=new Date(cursor),midnight=new Date(start);midnight.setHours(24,0,0,0);
    const seconds=Math.min(remaining,Math.ceil((midnight.getTime()-cursor)/1000));
    const sessions=state.actualSeconds[localDate(start)]||={};
    sessions[metricSession]=(sessions[metricSession]||0)+seconds;state.activity[localDate(start)]=true;
    cursor+=seconds*1000;remaining-=seconds;
  }
  timerTickAt+=elapsed*1000;save();
}
function toggleTimer(){
  if(timerId){captureTimer();clearInterval(timerId);timerId=null;render();}
  else{timerTickAt=Date.now();timerStart=timerTickAt;timerId=setInterval(()=>{if(Date.now()-timerTickAt>=15000)captureTimer();updateTimer();},1000);render();}
}
function updateTimer(){
  const element=document.getElementById('timer');
  if(element){const seconds=timerSeconds+(timerId?Math.floor((Date.now()-timerTickAt)/1000):0);element.textContent=`${String(Math.floor(seconds/60)).padStart(2,'0')}:${String(seconds%60).padStart(2,'0')}`;}
}
document.addEventListener('visibilitychange',()=>{
  if(document.hidden&&timerId){captureTimer();clearInterval(timerId);timerId=null;}
  if(!document.hidden)render();
});
window.addEventListener('pagehide',()=>{if(timerId)captureTimer();});
function metricsHtml(){
  const attempts=Object.values(state.attempts),correct=attempts.filter(x=>x.correct).length;
  const recent=Array.from({length:7},(_,i)=>{const date=new Date();date.setDate(date.getDate()-6+i);const stamp=localDate(date);return {stamp,seconds:Object.values(state.actualSeconds[stamp]||{}).reduce((a,b)=>a+b,0)};});
  const max=Math.max(60,...recent.map(x=>x.seconds));
  return `<div class="card"><h2>真实学习记录</h2><div class="stats">${stat('实际累计分钟',Math.floor(actualSeconds()/60))}${stat('连续学习天数',streak())}${stat('答题正确率',attempts.length?Math.round(correct/attempts.length*100)+'%':'—')}</div><p class="muted">实际时长来自专注计时，每15秒保存；切到后台会暂停。旧记录只有计划分钟，不补算实际时长。多设备同时计时会按会话相加。</p><h3>最近7天实际时长</h3><div class="time-chart">${recent.map(x=>`<div class="time-column"><span>${Math.floor(x.seconds/60)}分</span><div class="time-track"><div style="height:${x.seconds/max*100}%"></div></div><small>${x.stamp.slice(5)}</small></div>`).join('')}</div><p class="muted">已记录 ${attempts.length} 次新答题。单题成绩自动保存；本程序尚无整套模拟考试评分。</p></div>`;
}
