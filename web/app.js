"use strict";
const $=id=>document.getElementById(id);
const source=$("source"),target=$("target"),input=$("input"),output=$("output");
let status={languages:{vi:"Tiếng Việt",en:"English"},installed:[],voice:[],install:{running:false},runtime:false};
let last=null,busy=false,toastTimer,recording=null,voiceBusy=false,requestID=0;
function canRecord(lang){return status.voice.includes(lang)||(lang==="auto"&&status.voiceAuto)}
const storage={get(k){try{return JSON.parse(localStorage.getItem(k)||"[]")}catch{return[]}},set(k,v){try{localStorage.setItem(k,JSON.stringify(v))}catch{toast("Không thể lưu dữ liệu trong trình duyệt.")}}};
function toast(message){$("toast").textContent=message;$("toast").classList.add("show");clearTimeout(toastTimer);toastTimer=setTimeout(()=>$("toast").classList.remove("show"),4200)}
async function api(url,body,raw=false){
 const resp=await fetch(url,body===undefined?{}:{method:"POST",headers:{"Content-Type":raw?"audio/wav":"application/json"},body:raw?body:JSON.stringify(body)});
 const data=await resp.json();if(!resp.ok)throw Error(data.error||"Lỗi xử lý");return data;
}
function languageName(code){return status.languages[code]||code}
function route(a,b){
 if(a===b)return[a];const queue=[[a]],seen=new Set([a]);while(queue.length){const path=queue.shift();for(const [x,y] of status.installed){if(x!==path.at(-1)||seen.has(y))continue;if(y===b)return [...path,y];seen.add(y);queue.push([...path,y])}}return null
}
function selectLanguages(){
 for(const [sel,auto] of [[source,true],[target,false]]){
  const current=sel.value;sel.replaceChildren();
  if(auto){const o=new Option("Tự nhận diện","auto");sel.append(o)}
  for(const [code,title] of Object.entries(status.languages)) sel.append(new Option(title,code));
  sel.value=[...sel.options].some(o=>o.value===current)?current:(auto?"vi":"en")
 }
}
function updateRoute(){
 const a=source.value,b=target.value,r=route(a,b);
 $("routeStatus").textContent=!status.runtime?"Cần cài requirements.txt":a==="auto"?"Tự nhận diện ngôn ngữ khi dịch":r?(r.length>2?"Dịch qua "+languageName(r[1]):r.length===1?"Cùng ngôn ngữ":"Model sẵn sàng · Dịch offline"):"Chưa có model · Mở Models để cài đặt";
 const mic=$("mic");
 mic.title=recording?"Dừng thu âm":voiceBusy?"Đang xử lý…":canRecord(a)?(a==="auto"?"Thu âm · Tự nhận diện 5 ngôn ngữ":"Thu âm · "+languageName(a)):"Chọn ngôn ngữ có sẵn trong mục TinyASR.";
 mic.setAttribute("aria-label",mic.title);
 mic.setAttribute("aria-pressed",String(!!recording));
 mic.disabled=!recording&&(voiceBusy||!canRecord(a));
 source.disabled=target.disabled=$("swap").disabled=!!recording||voiceBusy;
 document.querySelectorAll("[data-example]").forEach(button=>button.disabled=!!recording||voiceBusy);
 $("translateBtn").disabled=busy||voiceBusy||!!recording||!input.value.trim();
 $("count").textContent=input.value.length.toLocaleString("vi-VN")+" / 12.000";
}
function renderModels(){
 const localVoices=Object.entries(status.tts?.choices||{});
 $("ttsStatus").textContent=localVoices.length?"Sẵn sàng offline · "+localVoices.map(([lang,voices])=>languageName(lang)+" ("+voices.length+" giọng)").join(" / "):"Chưa có gói giọng đọc.";
 const el=$("modelList");el.replaceChildren();
 for(const [code,title] of Object.entries(status.languages)){
  if(code==="en")continue;
  const ready=status.installed.some(([a,b])=>a==="en"&&b===code)&&status.installed.some(([a,b])=>a===code&&b==="en");
  const c=document.createElement("div");c.className="model-card";const block=document.createElement("div");const b=document.createElement("b"),s=document.createElement("small");
  b.textContent=title;s.textContent=ready?"Sẵn sàng · 2 chiều":"English ↔ "+title;block.append(b,s);const btn=document.createElement("button");
  btn.textContent=ready?"Đã cài":"Tải gói ↓";btn.disabled=ready||status.install.running||!status.runtime;btn.onclick=async()=>{if(!confirm("Tải các model "+title+" ↔ English từ Internet?"))return;try{await api("/api/install",{languages:[code]});await refresh()}catch(e){toast(e.message)}};c.append(block,btn);el.append(c)
 }
 const msg=$("modelMessage");msg.classList.toggle("error",!!status.install.error);
 msg.textContent=!status.runtime?"Chưa cài engine. Chạy setup đúng nền tảng (xem README).":status.install.error?"Cài đặt thất bại: "+status.install.error:status.install.running?status.install.message:status.install.message||"Chọn gói ngôn ngữ để cài đặt. Cần Internet khi tải model.";
 $("voiceStatus").textContent=status.voice.length?"Sẵn sàng offline · "+status.voice.map(languageName).join(" / ")+(status.voiceAuto?" · Tự nhận diện":""):"Chưa có TinyASR. Kiểm tra cài đặt trong README.";
}
async function refresh(){
 try{
  const next=await api("/api/status");
  const changed=JSON.stringify(next.languages)!==JSON.stringify(status.languages);
  status=next;if(changed)selectLanguages();
  configureSpeech();
  const ready=status.runtime&&status.installed.some(([a,b])=>a==="vi"&&b==="en")&&status.installed.some(([a,b])=>a==="en"&&b==="vi");
  $("statusButton").classList.toggle("pending",!ready);
  $("statusText").textContent=ready?"Offline ready":status.install.running?"Đang tải model":!status.runtime?"Cần cài engine":"Chưa cài model";
  updateRoute();renderModels()
 }catch(e){$("statusText").textContent="Mất kết nối local";$("statusButton").classList.add("pending")}
}
function go(page){
 if(recording||voiceBusy)return toast("Hãy dừng thu âm và đợi nhận dạng xong.");
 stopSpeech();
 document.querySelectorAll(".page").forEach(e=>e.classList.toggle("hidden",e.id!==page));
 document.querySelectorAll(".nav").forEach(e=>e.classList.toggle("active",e.dataset.page===page));
 $("pageLabel").textContent={translate:"Translate",history:"History",saved:"Saved",models:"Models"}[page];
 if(page==="history"||page==="saved")renderEntries(page);
 if(page==="models")refresh();
}
function resetResult(){last=null;output.textContent="Bản dịch sẽ xuất hiện ở đây.";output.classList.add("empty");$("routeTag").textContent="LOCAL AI";$("detected").textContent="";$("favorite").textContent="☆"}
function changeInput(){stopSpeech();requestID++;resetResult();updateRoute()}
input.oninput=changeInput;source.onchange=changeInput;target.onchange=changeInput;
async function perform(){
 if(busy||recording||voiceBusy||!input.value.trim())return;
 if(!status.runtime){toast("Vui lòng cài engine bằng setup trước.");go("models");return}
 const id=++requestID;
 const original=input.value,src=source.value,dst=target.value;
 busy=true;updateRoute();output.classList.add("empty");output.textContent="Đang dịch trên thiết bị…";$("translateBtn").firstChild.textContent="Đang dịch… ";
 try{
  const r=await api("/api/translate",{text:original,source:src,target:dst});
  if(id!==requestID)return;
  output.textContent=r.text;output.classList.remove("empty");$("routeTag").textContent=r.route.length>2?"PIVOT · LOCAL":"LOCAL AI";
  $("detected").textContent=src==="auto"?"Nhận diện: "+languageName(r.source):"";
  $("routeStatus").textContent="Hoàn tất trên thiết bị";
  last={id:Date.now()+"-"+Math.random().toString(16).slice(2),original,text:r.text,source:r.source,target:r.target,time:Date.now()};
  const history=storage.get("tt-history");storage.set("tt-history",[last,...history].slice(0,100));$("favorite").textContent="☆";
 }catch(e){if(id===requestID){resetResult();toast(e.message);$("routeStatus").textContent=e.message}}
 finally{busy=false;$("translateBtn").firstChild.textContent="Dịch ngay ";updateRoute()}
}
$("translateBtn").onclick=perform;input.onkeydown=e=>{if(e.key==="Enter"&&(e.ctrlKey||e.metaKey)){e.preventDefault();perform()}};
$("swap").onclick=()=>{if(recording)return toast("Dừng thu âm trước khi đổi ngôn ngữ.");const a=source.value==="auto"?(last?.source||"vi"):source.value,b=target.value;const old=last?.text;source.value=b;target.value=a;if(old!==undefined)input.value=old;changeInput()};
$("clear").onclick=()=>{input.value="";changeInput();input.focus()};
$("paste").onclick=async()=>{try{input.value=(await navigator.clipboard.readText()).slice(0,12000);changeInput()}catch{toast("Không thể đọc clipboard. Hãy dùng Ctrl+V.")}};
$("copy").onclick=async()=>{if(!last)return toast("Chưa có bản dịch.");try{await navigator.clipboard.writeText(last.text);toast("Đã sao chép.")}catch{toast("Hãy chọn văn bản và sao chép thủ công.")}};
$("download").onclick=()=>{if(!last)return toast("Chưa có bản dịch.");const url=URL.createObjectURL(new Blob([last.text],{type:"text/plain;charset=utf-8"}));const a=document.createElement("a");a.href=url;a.download="tesse-translation.txt";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)};
$("favorite").onclick=()=>{if(!last)return toast("Chưa có bản dịch.");const saved=storage.get("tt-saved");if(saved.some(x=>x.id===last.id)){storage.set("tt-saved",saved.filter(x=>x.id!==last.id));$("favorite").textContent="☆";toast("Đã bỏ lưu.")}else{storage.set("tt-saved",[last,...saved].slice(0,200));$("favorite").textContent="★";toast("Đã lưu bản dịch.")}};
function renderEntries(page){
 const key=page==="history"?"tt-history":"tt-saved",el=$(page+"Entries");el.replaceChildren();
 const data=storage.get(key);if(!data.length){const e=document.createElement("div");e.className="empty-list";e.textContent="Chưa có bản dịch.";el.append(e);return}
 for(const entry of data){
  const c=document.createElement("article");c.className="entry";
  const meta=document.createElement("div");meta.className="meta";const m=document.createElement("span");m.textContent=languageName(entry.source)+" → "+languageName(entry.target)+"  ·  "+new Date(entry.time).toLocaleString("vi-VN");
  const actions=document.createElement("div");const reopen=document.createElement("button");reopen.textContent="Mở lại ↗";reopen.onclick=()=>{source.value=entry.source;target.value=entry.target;input.value=entry.original;changeInput();last=entry;output.textContent=entry.text;output.classList.remove("empty");$("favorite").textContent=storage.get("tt-saved").some(x=>x.id===entry.id)?"★":"☆";go("translate")};
  const del=document.createElement("button");del.textContent="Xóa";del.onclick=()=>{storage.set(key,storage.get(key).filter(x=>x.id!==entry.id));renderEntries(page)};actions.append(reopen,del);meta.append(m,actions);
  const original=document.createElement("p");original.textContent=entry.original;const result=document.createElement("div");result.className="result";result.textContent=entry.text;c.append(meta,original,result);el.append(c)
 }
}
$("clearHistory").onclick=()=>{if(confirm("Xóa toàn bộ lịch sử trên thiết bị này?")){storage.set("tt-history",[]);renderEntries("history")}};
document.querySelectorAll("[data-page]").forEach(e=>e.onclick=()=>go(e.dataset.page));
document.querySelectorAll("[data-go]").forEach(e=>e.onclick=()=>go(e.dataset.go));
document.querySelectorAll("[data-example]").forEach(e=>e.onclick=()=>{source.value="vi";target.value="en";input.value=e.dataset.example;changeInput();input.focus()});
$("statusButton").onclick=()=>go("models");$("refresh").onclick=refresh;
const speechVoice=$("speechVoice"),readRate=$("readRate"),previewLang=$("previewLang");
const selectedVoices={};
const previews={
 vi:["Tiếng Việt","Xin chào, rất vui được gặp bạn."],
 en:["Anh (Mỹ)","Hello, how are you today?"],
 zh:["Trung (Phổ thông)","你好，很高兴认识你。"],
 es:["Tây Ban Nha","Buenos días, muchas gracias por tu ayuda."],
 fr:["Pháp","Bonjour, merci beaucoup pour votre aide."]
};
let playback=null;
function idleSpeech(){
 $("speechState").textContent="Offline · "+previewLang.options.length+" ngôn ngữ";
}
function renderVoices(){
 const lang=previewLang.value;
 speechVoice.replaceChildren();
 const voices=status.tts.choices[lang];
 for(const region of lang==="vi"?["Bắc","Trung","Nam"]:[null]){
  const group=region?document.createElement("optgroup"):speechVoice;
  if(region)group.label="Miền "+region;
  for(const v of voices){
   if(region&&v.region!==region)continue;
   const gender=v.gender==="female"?"Nữ":"Nam";
   group.append(new Option(gender+" · "+v.name+(region?" · "+region:""),v.name));
  }
  if(region)speechVoice.append(group);
 }
 speechVoice.value=selectedVoices[lang];
}
function configureSpeech(){
 if(!status.tts?.choices||previewLang.options.length)return;
 const prefs=storage.get("tt-speech");
 for(const [code,[name]] of Object.entries(previews)){
  const voices=status.tts.choices[code];
  if(!voices?.length)continue;
  const saved=prefs?.voices?.[code]??(code==="vi"?prefs?.voice:null);
  selectedVoices[code]=voices.some(v=>v.name===saved)?saved:status.tts.languages[code];
  previewLang.append(new Option(name,code));
 }
 if(!previewLang.options.length)return;
 if(Object.hasOwn(selectedVoices,prefs?.lang))previewLang.value=prefs.lang;
 renderVoices();
 readRate.value=[...readRate.options].some(o=>o.value===prefs?.rate)?prefs.rate:"1";
 $("speechTools").hidden=false;
 idleSpeech();
}
function stopSpeech(){
 const p=playback;if(!p)return;
 playback=null;p.controller.abort();
 if(p.audio){p.audio.pause();URL.revokeObjectURL(p.audio.src)}
 if(p.utterance)window.speechSynthesis.cancel();
 p.button.classList.remove("reading");$("stopSpeech").hidden=true;
 idleSpeech();
}
function saveSpeech(){
 storage.set("tt-speech",{voices:selectedVoices,lang:previewLang.value,rate:readRate.value});
}
previewLang.onchange=()=>{stopSpeech();renderVoices();saveSpeech()};
speechVoice.onchange=()=>{stopSpeech();selectedVoices[previewLang.value]=speechVoice.value;saveSpeech()};
readRate.onchange=()=>{
 saveSpeech();
 if(playback?.audio)playback.audio.playbackRate=Number(readRate.value);
};
function speechChunks(text,lang){
 const chunks=[];
 const limit=lang==="zh"?75:200;
 while(text){
  if(text.length<=limit){chunks.push(text);break}
  const head=text.slice(0,limit);
  let cut=Math.max(...[". ","! ","? ","\n","。","！","？","；"].map(s=>head.lastIndexOf(s)+1));
  if(cut<1)cut=Math.max(head.lastIndexOf(" "),head.lastIndexOf("，")+1);
  if(cut<1)cut=/[\uD800-\uDBFF]$/.test(head)?limit-1:limit;
  chunks.push(text.slice(0,cut));text=text.slice(cut).trimStart();
 }
 return chunks;
}
async function speak(text,lang,button){
 const toggle=playback?.button===button;
 stopSpeech();
 if(toggle)return;
 if(recording||voiceBusy)return toast("Hãy dừng thu âm trước khi nghe.");
 if(!text?.trim())return toast("Không có văn bản.");
 if(!lang)return toast("Chọn ngôn ngữ nguồn hoặc dịch trước để nhận diện.");
 const p={button,controller:new AbortController(),voice:selectedVoices[lang]};
 playback=p;button.classList.add("reading");$("stopSpeech").hidden=false;
 const fail=err=>{if(playback===p){stopSpeech();toast(err.message||"Không thể phát âm thanh.")}};
 const done=()=>{if(playback===p)stopSpeech()};
 if(Object.hasOwn(previews,lang)){
  if(!p.voice)return fail(Error("Thiếu gói giọng đọc offline cho "+languageName(lang)+"."));
  const parts=speechChunks(text.trim(),lang);
  async function playPart(i){
   if(playback!==p)return;
   if(i===parts.length)return done();
   const progress=parts.length>1?" "+(i+1)+"/"+parts.length:"";
   $("speechState").textContent="Đang tạo giọng đọc…"+progress;
   try{
    const resp=await fetch("/api/tts",{method:"POST",headers:{"Content-Type":"application/json"},
     body:JSON.stringify({text:parts[i],lang,voice:p.voice}),signal:p.controller.signal});
    if(!resp.ok)throw Error((await resp.json()).error);
    const audio=await resp.blob();if(playback!==p)return;
    p.audio=new Audio(URL.createObjectURL(audio));
    p.audio.playbackRate=Number(readRate.value);
    p.audio.onended=()=>{URL.revokeObjectURL(p.audio.src);p.audio=null;playPart(i+1)};
    p.audio.onerror=()=>fail(Error("Không thể phát giọng đọc."));
    $("speechState").textContent="Đang đọc · "+p.voice+progress;
    await p.audio.play();
   }catch(e){fail(e)}
  }
  return playPart(0);
 }
 // For other languages use only system voices explicitly marked as local.
 const voice=window.speechSynthesis?.getVoices().find(v=>v.localService&&v.lang.toLowerCase().split("-")[0]===lang);
 if(!voice)return fail(Error("Chưa có giọng đọc offline cho "+languageName(lang)+"."));
 const u=p.utterance=new SpeechSynthesisUtterance(text);
 u.voice=voice;u.lang=voice.lang;u.rate=Number(readRate.value);u.onend=done;u.onerror=()=>fail(Error("Không thể đọc văn bản."));
 $("speechState").textContent="Đang đọc · "+languageName(lang);speechSynthesis.speak(u);
}
$("stopSpeech").onclick=stopSpeech;
$("previewVoice").onclick=e=>speak(previews[previewLang.value][1],previewLang.value,e.currentTarget);
$("speakSource").onclick=e=>speak(input.value,source.value==="auto"?last?.source:source.value,e.currentTarget);
$("speakTarget").onclick=e=>speak(last?.text,last?.target,e.currentTarget);
function toWav(chunks,rate){
 // Downsample to 16 kHz mono signed PCM using averaged source intervals.
 const length=chunks.reduce((a,b)=>a+b.length,0),samples=new Float32Array(length);let offset=0;
 for(const c of chunks){samples.set(c,offset);offset+=c.length}
 const factor=rate/16000,n=Math.min(60*16000,Math.floor(length/factor)),buf=new ArrayBuffer(44+n*2),v=new DataView(buf);
 function str(at,s){for(let i=0;i<s.length;i++)v.setUint8(at+i,s.charCodeAt(i))}
 str(0,"RIFF");v.setUint32(4,36+n*2,true);str(8,"WAVE");str(12,"fmt ");v.setUint32(16,16,true);v.setUint16(20,1,true);v.setUint16(22,1,true);v.setUint32(24,16000,true);v.setUint32(28,32000,true);v.setUint16(32,2,true);v.setUint16(34,16,true);str(36,"data");v.setUint32(40,n*2,true);
 for(let i=0;i<n;i++){let a=Math.floor(i*factor),b=Math.max(a+1,Math.floor((i+1)*factor)),sum=0;for(let j=a;j<Math.min(b,length);j++)sum+=samples[j];let s=Math.max(-1,Math.min(1,sum/(b-a)));v.setInt16(44+i*2,s<0?s*32768:s*32767,true)}
 return buf;
}
async function stopRecording(){
 const r=recording;if(!r)return;
 recording=null;voiceBusy=true;clearTimeout(r.timer);
 r.stream.getTracks().forEach(t=>t.stop());r.node.disconnect();r.src.disconnect();
 $("mic").classList.remove("recording");$("mic").textContent="…";updateRoute();
 try{
  await r.ctx.close();
  if(!r.chunks.length)throw Error("Không có âm thanh.");
  toast("Đang nhận dạng giọng nói offline…");
  const result=await api("/api/voice?lang="+r.lang,toWav(r.chunks,r.rate),true);
  if(!result.text.trim())return toast("Không nhận diện được giọng nói.");
  if(r.lang==="auto"&&!input.value.trim()){
   source.value=result.source;
   if(target.value===result.source)target.value=result.source==="vi"?"en":"vi";
  }
  input.value=(input.value+" "+result.text).trim().slice(0,12000);
  changeInput();toast("Đã nhận dạng "+languageName(result.source)+". Bấm Dịch ngay.");
 }catch(e){toast(e.message)}
 finally{voiceBusy=false;$("mic").replaceChildren(micIcon);updateRoute()}
}
const micIcon=$("mic").firstElementChild;
$("mic").onclick=async()=>{
 if(recording)return stopRecording();
 if(voiceBusy||!canRecord(source.value))return;
 stopSpeech();
 voiceBusy=true;updateRoute();
 let stream,ctx;
 try{
  stream=await navigator.mediaDevices.getUserMedia({audio:{channelCount:1,echoCancellation:true}});
  ctx=new (window.AudioContext||window.webkitAudioContext)();await ctx.resume();
  const src=ctx.createMediaStreamSource(stream),node=ctx.createScriptProcessor(4096,1,1),chunks=[],r={ctx,src,node,chunks,stream,rate:ctx.sampleRate,lang:source.value};
  node.onaudioprocess=e=>{if(recording===r)chunks.push(new Float32Array(e.inputBuffer.getChannelData(0)))};
  const mute=ctx.createGain();mute.gain.value=0;src.connect(node);node.connect(mute);mute.connect(ctx.destination);
  recording=r;r.timer=setTimeout(stopRecording,60000);source.disabled=true;target.disabled=true;$("mic").classList.add("recording");$("mic").textContent="■";toast("Đang thu âm · Bấm lại để dừng (tối đa 60 giây).")
 }catch(e){if(stream)stream.getTracks().forEach(t=>t.stop());if(ctx)ctx.close();toast("Không thể mở microphone: "+e.message)}
 finally{voiceBusy=false;updateRoute()}
};
refresh();setInterval(refresh,2200);
