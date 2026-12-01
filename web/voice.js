/* Public preview: unified playback controls, no online speech enabled by default. */
let currentAudio=null;
let speechRate=0.85;
const publicSpeechMessage='公开源码预览版默认关闭语音，未发送文本。请先审核并接入已获授权的供应商。';
function stopAudio(){if(currentAudio){currentAudio.pause();currentAudio.removeAttribute('src');currentAudio.load();currentAudio=null;}}
function syncVoices(){
  if([0.75,0.85,1].includes(state.settings.rate))speechRate=state.settings.rate;
  document.querySelectorAll('[aria-label="语速"]').forEach(el=>el.value=String(speechRate));
}
function setVoice(){notify(publicSpeechMessage);}
function setSpeechRate(value){speechRate=Number(value);state.settings.rate=speechRate;save();}
function speechText(value){return String(value).replace(/\n+/g,' ');}
function listenStatus(text){const el=document.getElementById('audioStatus');if(el)el.textContent=text;}
function speak(text,isListening=false){
  stopAudio();
  // Deliberately no fetch, Audio URL, SpeechSynthesis call or implicit fallback.
  if(isListening)listenStatus(publicSpeechMessage);else notify(publicSpeechMessage);
}
function playListening(){speak(topic().audio,true);}
function voiceSettings(){return `<details class="audio-panel"><summary>可替换语音接口 · 默认关闭</summary><p>${publicSpeechMessage}</p><p class="muted">本目录不含Edge适配器、模型或MP3。系统语音、Piper、Azure均为后续选项，尚未接入；选择前须分别核对引擎、模型、服务及输出权利。个人学习版的Edge TTS未被替换。</p><button class="speech" onclick="stopAudio();listenStatus('已停止')">停止</button></details>`;}
function rateControl(){return `<select aria-label="语速" onchange="setSpeechRate(this.value)">${[[0.75,'0.75× 慢速'],[0.85,'0.85× 清晰'],[1,'1× 正常']].map(([value,label])=>`<option value="${value}" ${speechRate===value?'selected':''}>${label}</option>`).join('')}</select>`;}
function speakButton(text,label='♫ 朗读'){return `<button class="speech" data-say="${esc(text)}" onclick="speak(this.dataset.say)">${label}</button>`;}
