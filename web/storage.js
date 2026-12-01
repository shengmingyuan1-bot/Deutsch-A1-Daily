/* SQLite synchronisation. Browser storage is a recovery copy and pending outbox. */
(() => {
  'use strict';
  const key = 'deutsch-a1-daily-public-demo-v1';
  const maps = ['days','known','memorized','drafts','checks','answers','wrong',
    'actualSeconds','activity','reviews','attempts','scores','settings'];
  const clone = value => value === undefined ? undefined : JSON.parse(JSON.stringify(value));
  const object = value => value !== null && typeof value === 'object' && !Array.isArray(value);
  const equal = (a,b) => {
    if (a === b) return true;
    if (!object(a) || !object(b)) return JSON.stringify(a) === JSON.stringify(b);
    const keys = Object.keys(a);
    return keys.length === Object.keys(b).length && keys.every(k => Object.hasOwn(b,k) && equal(a[k],b[k]));
  };
  const normalise = value => {
    const result = {minutes:30,day:0,contentPackId:'public-demo-library-20261201',...clone(value || {})};
    for (const map of maps) if (!object(result[map])) result[map] = {};
    return result;
  };
  function merge(base, local, remote, path=[], conflicts=[]) {
    if (equal(local,base)) return {value:clone(remote),conflicts};
    if (equal(remote,base) || equal(local,remote)) return {value:clone(local),conflicts};
    if (object(local) && object(remote) && (base === undefined || object(base))) {
      const value = {};
      for (const k of new Set([...Object.keys(base||{}),...Object.keys(local),...Object.keys(remote)])) {
        if (['__proto__','prototype','constructor'].includes(k)) throw Error('记录包含无效字段');
        const part = merge(base?.[k],local[k],remote[k],[...path,k],conflicts).value;
        if (part !== undefined) value[k] = part;
      }
      return {value,conflicts};
    }
    conflicts.push({path,local:clone(local),remote:clone(remote)});
    return {value:clone(local),conflicts};
  }
  function setPath(target,path,value) {
    let node = target;
    for (const key of path.slice(0,-1)) {if(!object(node[key]))node[key]={};node=node[key];}
    if (value === undefined) delete node[path.at(-1)];
    else node[path.at(-1)] = clone(value);
  }
  function meaningful(value) {
    return maps.some(k => k !== 'settings' && Object.keys(value?.[k]||{}).length > 0);
  }
  let cfg, base, revision=0, serverId=null, ready=false, busy=false, timer, conflicts=[];
  let initialEnvelope, legacy, errorText='', panel, status, retryButton, pollTimer;
  let lastSaved = null;
  function readLocal(name) { try { return JSON.parse(localStorage.getItem(name)||'null'); } catch { return null; } }
  function localValue(name) { try { return localStorage.getItem(name); } catch { return null; } }
  function initialState() {
    initialEnvelope = readLocal(key+'-sync-v2');
    legacy = readLocal(key);
    return normalise(initialEnvelope?.dirty ? initialEnvelope.state : legacy);
  }
  function dirty() { return !base || !equal(cfg.getState(),base); }
  function localCopy() {
    for(const conflict of conflicts)conflict.local=clone(conflict.path.reduce((node,key)=>node?.[key],cfg.getState()));
    try {
      localStorage.setItem(key,JSON.stringify(cfg.getState()));
      localStorage.setItem(key+'-sync-v2',JSON.stringify({serverId,revision,base,
        state:cfg.getState(),dirty:dirty(),conflicts,updatedAt:new Date().toISOString()}));
      cfg.onLocalStorage(true);
    } catch { cfg.onLocalStorage(false); }
  }
  function message(text,kind='') {
    if (status) {status.textContent=text; status.dataset.kind=kind;}
  }
  function updateView() {
    const active = document.activeElement;
    if (!active || !active.matches('textarea,input:not([type=checkbox]),select')) cfg.onChange();
  }
  async function request(url, options={}) {
    const controller = new AbortController();
    const timeout = setTimeout(()=>controller.abort(),12000);
    try {
      const response = await fetch(url,{cache:'no-store',...options,signal:controller.signal});
      let data;
      try { data = await response.json(); } catch { throw Error('服务未返回有效数据，请检查程序是否已启动'); }
      if (!response.ok && response.status !== 409) throw Error(data.error||`HTTP ${response.status}`);
      return {response,data};
    } finally {clearTimeout(timeout);}
  }
  const post = (url,payload) => request(url,{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({clientVersion:2,...payload})});
  function showConflicts() {
    panel.replaceChildren();
    panel.hidden = !conflicts.length;
    if (!conflicts.length) return;
    const title=document.createElement('h3');title.textContent='两台设备修改了同一条记录';panel.append(title);
    const hint=document.createElement('p');hint.textContent='两份内容都已保留。请逐项选择；其他更新会继续保留。也可以先到“记录”导出本页副本。';panel.append(hint);
    for (const [index,conflict] of conflicts.entries()) {
      const row=document.createElement('div');row.className='sync-conflict';
      const label=document.createElement('strong');label.textContent=conflict.path.join(' / ');row.append(label);
      for (const [side,title] of [['local','本页'],['remote','数据库']]) {
        const text=document.createElement('pre');text.textContent=title+'：'+(JSON.stringify(conflict[side])??'已删除');row.append(text);
        const button=document.createElement('button');button.className='button secondary small';button.textContent='采用'+title;
        button.onclick=()=>resolve(index,side);row.append(button);
      }
      panel.append(row);
    }
    message('有同步冲突待选择；本页修改尚未全部保存到 SQLite。','error');
  }
  function resolve(index,side) {
    const conflict=conflicts[index];
    const value=clone(cfg.getState());
    const chosen=side==='local'?conflict.path.reduce((node,key)=>node?.[key],value):conflict.remote;
    setPath(value,conflict.path,chosen);cfg.setState(value);
    conflicts.splice(index,1);localCopy();showConflicts();updateView();
    if (!conflicts.length) {message('正在保存你的选择…');void flush();}
  }
  function receive(data) {
    if (serverId && data.serverId !== serverId) throw Error('数据库标识已改变：请先导出本页记录，再重新打开页面合并');
    const remote=normalise(data.state);
    const result=merge(base||normalise(null),cfg.getState(),remote);
    base=clone(remote);revision=data.revision;serverId=data.serverId;
    cfg.setState(normalise(result.value));conflicts=result.conflicts;localCopy();showConflicts();
    updateView();
  }
  async function flush() {
    clearTimeout(timer);
    if (busy || conflicts.length) return false;
    if (!ready) return start();
    busy=true;
    try {
      for (let attempt=0;dirty() && attempt<8;attempt++) {
        const sent=clone(cfg.getState());
        message('正在保存学习记录…');
        const {response,data}=await post('/api/study-state',{revision,state:sent});
        if (response.status===409) {
          receive(data);
          if (conflicts.length) return false;
          continue;
        }
        // Edits made while the request was in flight remain pending.
        const remote=normalise(data.state);
        const result=merge(sent,cfg.getState(),remote);
        base=clone(remote);revision=data.revision;serverId=data.serverId;
        cfg.setState(normalise(result.value));conflicts=result.conflicts;
        lastSaved=new Date();localCopy();showConflicts();
        if (conflicts.length) return false;
      }
      errorText='';
      if (dirty()) {message('其他设备正在更新，稍后继续保存…');timer=setTimeout(flush,1500);return false;}
      message('✓ 学习记录已保存到 SQLite · 版本 '+revision+(lastSaved?' · '+lastSaved.toLocaleTimeString():''),'saved');
      return true;
    } catch (error) {
      errorText=error.name==='AbortError'?'连接电脑超时':error.message;
      localCopy();message('尚未保存到 SQLite：'+errorText+'。已尝试保留本页副本，联网后会重试；请勿清除浏览器数据。','error');
      return false;
    } finally {busy=false;}
  }
  function save() {
    localCopy();
    if (conflicts.length) {showConflicts();return;}
    message('修改待保存…');clearTimeout(timer);timer=setTimeout(flush,450);
  }
  async function start() {
    if (busy) return false;
    busy=true;message('正在读取 SQLite 学习记录…');
    try {
      let {data}=await request('/api/study-state');
      let migrated=null;
      const envelope=initialEnvelope||readLocal(key+'-sync-v2');
      const unknownPending=envelope?.dirty && !envelope.serverId;
      const old=unknownPending?envelope.state:legacy;
      if ((!envelope || unknownPending) && meaningful(old) && (unknownPending || !localValue(key+'-legacy-v2'))) {
        ({data:migrated}=await post('/api/study-import',{state:old}));
        data=migrated;
        try {localStorage.setItem(key+'-legacy-v2','done');localStorage.setItem(key+'-legacy-archive',JSON.stringify(old));} catch {}
      }
      serverId=data.serverId;revision=data.revision;base=normalise(data.state);
      if (envelope?.dirty && !unknownPending) {
        if (envelope.serverId !== serverId || !envelope.base) throw Error('本页有来自其他数据库的待保存记录，请先导出备份后合并导入');
        const result=merge(normalise(envelope.base),normalise(envelope.state),base);
        // A refresh must never silently resolve an earlier same-field conflict.
        for(const pending of envelope.conflicts||[]){
          const at=(value,path)=>path.reduce((node,key)=>node?.[key],value);
          const local=at(result.value,pending.path),remote=at(base,pending.path);
          if(!equal(local,remote)&&!result.conflicts.some(c=>equal(c.path,pending.path)))
            result.conflicts.push({path:pending.path,local:clone(local),remote:clone(remote)});
        }
        cfg.setState(normalise(result.value));conflicts=result.conflicts;
      } else cfg.setState(clone(base));
      ready=true;initialEnvelope=null;localCopy();showConflicts();updateView();
      if (!conflicts.length) {
        message(migrated?.skippedFields?'旧记录已合并；相同字段保留数据库版本，原浏览器副本可在“记录”导出。':'✓ 已从 SQLite 读取学习记录 · 版本 '+revision,'saved');
        if (dirty()) timer=setTimeout(flush,0);
      }
      return true;
    } catch (error) {
      message('数据库连接失败：'+error.message+'。可使用本页副本，修改会等待重试，请及时导出备份。','error');
      updateView();return false;
    } finally {busy=false;document.getElementById('main').inert=false;}
  }
  async function poll() {
    if (busy || conflicts.length || document.hidden) return;
    if (!ready) {void start();return;}
    if (dirty()) {void flush();return;}
    busy=true;
    try {
      const {data}=await request('/api/study-state');
      if (data.revision !== revision || data.serverId !== serverId) receive(data);
      if (!conflicts.length) message('✓ 已与 SQLite 同步 · 版本 '+revision,'saved');
    } catch (error) {message('与电脑连接中断；本页副本已保留，恢复连接后自动重试。','error');}
    finally {busy=false;}
  }
  async function importData(value,replace=false) {
    if(value?.contentPackId!=='public-demo-library-20261201')throw Error('不允许导入个人学习版或其他题库的记录；两版数据保持分开');
    for (const k of maps.slice(0,7)) if (!object(value?.[k])) throw Error('备份缺少必要字段');
    if (![15,30,45].includes(value.minutes) || !Number.isInteger(value.day) || value.day<0 || value.day>27) throw Error('备份格式无效');
    if (!(await flush()) || busy || conflicts.length) throw Error('请先处理同步错误或冲突，再导入');
    if (replace) {
      cfg.setState(normalise(value));save();return flush();
    }
    busy=true;
    try {
      const {data}=await post('/api/study-import',{state:value});receive(data);
      message('备份已合并；已有字段保留数据库版本，原始导入内容已归档。','saved');return true;
    } finally {busy=false;}
  }
  function init(options) {
    cfg=options;
    const bar=document.createElement('div');bar.className='sync-bar';
    status=document.createElement('span');status.setAttribute('role','status');status.setAttribute('aria-live','polite');
    retryButton=document.createElement('button');retryButton.className='speech';retryButton.textContent='立即同步';retryButton.onclick=()=>void (dirty()?flush():poll());
    bar.append(status,retryButton);document.querySelector('header').after(bar);
    panel=document.createElement('section');panel.className='sync-panel';panel.hidden=true;bar.after(panel);
    document.getElementById('main').inert=true;
    document.addEventListener('visibilitychange',()=>{if(!document.hidden)void poll();else localCopy();});
    window.addEventListener('online',()=>void poll());
    window.addEventListener('pagehide',localCopy);
    window.addEventListener('beforeunload',event=>{if(ready&&dirty()){localCopy();event.preventDefault();event.returnValue='';}});
    pollTimer=setInterval(poll,6000);
    return start();
  }
  window.StudySync={initialState,normalise,merge,equal,init,save,flush,refresh:poll,importData,
    meta:()=>({revision,serverId,pending:dirty(),conflicts:clone(conflicts)}),
    legacyBackup:()=>readLocal(key+'-legacy-archive'),
    stop:()=>{clearInterval(pollTimer);clearTimeout(timer);}};
})();
