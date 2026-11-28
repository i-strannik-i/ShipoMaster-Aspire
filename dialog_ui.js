function syncJointInputs(){
  var auto=document.getElementById('auto_joints');if(!auto)return;
  var ids=['count_mode','DlinaShipa','KolPoVisote','KolPoDlinne','KolPoShirine'];
  for(var i=0;i<ids.length;i++){var field=document.getElementById(ids[i]);if(field)field.disabled=auto.checked;}
}
/* ES5: Aspire uses the Windows embedded HTML dialog. */
var aboutVersionChecked=false;
var updatePollTimer=null;
var settingsSaveTimer=null;
var settingsDirty=false;
var armedMouseAction=null;
var gadgetNoticeSeen='0',gadgetNoticeFocus=null;
function isGadgetNoticeOpen(){var box=document.getElementById('gadgetNotice');return !!box&&box.style.display!=='none';}
function syncGadgetNotice(){
  var sequence=document.getElementById('dialog_notice_sequence'),source=document.getElementById('dialog_notice'),box=document.getElementById('gadgetNotice');
  if(!sequence||!source||!box||!sequence.value||sequence.value==='0'||sequence.value===gadgetNoticeSeen)return;
  gadgetNoticeSeen=sequence.value;gadgetNoticeFocus=document.activeElement;
  document.getElementById('gadgetNoticeText').textContent=source.textContent;
  box.style.display='block';armedMouseAction=null;
  var ticket=document.getElementById('MouseActionTicket');if(ticket)ticket.value='';
  var ok=document.getElementById('GadgetNoticeOK');if(ok&&ok.focus)ok.focus();
}
function closeGadgetNotice(){
  var box=document.getElementById('gadgetNotice');if(box)box.style.display='none';
  if(gadgetNoticeFocus&&gadgetNoticeFocus.focus)gadgetNoticeFocus.focus();
  gadgetNoticeFocus=null;if(settingsDirty)queueSettingsSave();return false;
}
function armMouseAction(event,action){
  syncGadgetNotice();if(isGadgetNoticeOpen())return;
  event=event||window.event;
  var left=event&&(event.which?event.which===1:event.button===0||event.button===1);
  armedMouseAction=left?action:null;
}
function runMouseAction(event,action){
  syncGadgetNotice();if(isGadgetNoticeOpen()){armedMouseAction=null;return false;}
  if(armedMouseAction!==action)return false;
  armedMouseAction=null;
  document.getElementById('MouseActionTicket').value=action;
  document.getElementById('MouseRun').click();return false;
}
function blockDialogEnter(event){
  event=event||window.event;if(!event)return;
  syncGadgetNotice();
  if(isGadgetNoticeOpen()){
    if(event.key==='Tab'||event.keyCode===9||event.key==='Enter'||event.keyCode===13||event.key==='Escape'||event.keyCode===27){
      if(event.preventDefault)event.preventDefault();event.returnValue=false;event.cancelBubble=true;
      if(event.stopImmediatePropagation)event.stopImmediatePropagation();
      var ok=document.getElementById('GadgetNoticeOK');if(ok&&ok.focus)ok.focus();return false;
    }
    return;
  }
  if(event.type==='keydown'){
    armedMouseAction=null;
    var ticket=document.getElementById('MouseActionTicket');if(ticket)ticket.value='';
  }
  if(event.key!=='Enter'&&event.keyCode!==13&&event.which!==13)return;
  if(event.preventDefault)event.preventDefault();event.returnValue=false;event.cancelBubble=true;
  if(event.stopImmediatePropagation)event.stopImmediatePropagation();else if(event.stopPropagation)event.stopPropagation();
  if(event.type==='keydown'){
    var target=event.target||event.srcElement,tag=target?String(target.tagName).toLowerCase():'';
    if((tag==='input'||tag==='select')&&target.blur)target.blur();
    if(typeof updateLedCalculator==='function')updateLedCalculator();
    queueSettingsSave();
  }
  return false;
}
function isNativeFieldEditing(){
  var el=document.activeElement;if(!el)return false;
  var tag=String(el.tagName).toLowerCase(),type=String(el.type||'text').toLowerCase();
  return tag==='select'||tag==='textarea'||tag==='input'&&(type==='text'||type==='number'||type==='search');
}
function queueSettingsSave(event){
  if(isGadgetNoticeOpen()||event&&event.target&&/^(GadgetNotice|dialog_notice)/.test(event.target.id||''))return;
  if(event&&(event.type==='input'||event.type==='change')&&event.target&&!/^(Led|Cage|cage_|update_|MouseAction)/.test(event.target.id||'')){
    var hint=document.getElementById('kerf_tool_hint');if(hint)hint.textContent='Параметры изменены. Нажмите «Проверить и подобрать фрезы».';
  }
  if(event&&event.target&&/^(SaveSettings|CheckUpdate|PollUpdateCheck|InstallUpdate|CheckKerfTool)$/.test(event.target.id))return;
  if(event&&event.type==='click'){
    var target=event.target;
    while(target&&String(target.tagName).toLowerCase()!=='button')target=target.parentNode;
    if(!target)return;
    if(String(target.className||'').indexOf('ToolPicker')>=0){
      // The native picker callback saves every field after the modal closes.
      if(settingsSaveTimer!==null)window.clearTimeout(settingsSaveTimer);
      settingsSaveTimer=null;settingsDirty=false;return;
    }
  }
  settingsDirty=true;
  if(settingsSaveTimer!==null)window.clearTimeout(settingsSaveTimer);
  settingsSaveTimer=window.setTimeout(function(){
    settingsSaveTimer=null;
    // Native Lua callbacks steal focus from both text fields and SELECT popups.
    if(!updateCallbackSafe())return;
    settingsDirty=false;var button=document.getElementById('SaveSettings');if(button)button.click();
  },400);
}
function resizeDialogLayout(force){
  if(isNativeFieldEditing()&&force!==true)return;
  var header=document.getElementsByClassName('header')[0],body=document.getElementsByClassName('body')[0],tabs=document.getElementsByClassName('tabs')[0],dock=document.getElementById('bottomDock');
  if(!header||!body||!tabs||!dock)return;
  var top=header.offsetHeight+'px';if(body.style.top!==top)body.style.top=top;
  // Anchor both edges to the live CSS container. Aspire can retain the
  // initial document.clientHeight after its native dialog is enlarged.
  var pageTop=(18+tabs.offsetHeight+15)+'px',pageBottom=(dock.offsetHeight+18+10)+'px';
  var pages=document.getElementsByClassName('page');for(var i=0;i<pages.length;i++){
    if(pages[i].style.top!==pageTop)pages[i].style.top=pageTop;
    if(pages[i].style.bottom!==pageBottom)pages[i].style.bottom=pageBottom;
    if(pages[i].style.height!=='auto')pages[i].style.height='auto';
  }
}
function updateCallbackSafe(){return !isGadgetNoticeOpen()&&!isNativeFieldEditing()&&(!document.hasFocus||document.hasFocus());}
function pollUpdateProgress(){
  updatePollTimer=null;
  var state=document.getElementById('update_check_state'),button=document.getElementById('PollUpdateCheck');
  if(!state||!button)return;
  if(!updateCallbackSafe()){updatePollTimer=window.setTimeout(pollUpdateProgress,1000);return;}
  if(state.value==='pending'||state.value==='idle')button.click();
  refreshUpdateButton();
  if(state.value==='pending'||state.value==='idle')updatePollTimer=window.setTimeout(pollUpdateProgress,1000);
}
function showUpdateChecking(){
  aboutVersionChecked=true;
  var available=document.getElementById('update_available');if(available)available.value='0';
  refreshUpdateButton();
  document.getElementById('about_update_status').textContent='Проверяем новую версию на GitHub в фоне…';
  if(updatePollTimer===null)updatePollTimer=window.setTimeout(pollUpdateProgress,1000);
}
function checkVersionOnAbout(){
  if(aboutVersionChecked)return;
  if(!updateCallbackSafe()){window.setTimeout(checkVersionOnAbout,1000);return;}
  aboutVersionChecked=true;
  window.setTimeout(function(){
    if(!updateCallbackSafe()){aboutVersionChecked=false;window.setTimeout(checkVersionOnAbout,1000);return;}
    document.getElementById('CheckUpdate').click();
  },30);
}
function refreshUpdateButton(){
  var value=document.getElementById('update_available');if(!value)return;
  var available=value.value==='1',notice=document.getElementById('startupUpdateNotice');
  document.getElementById('InstallUpdate').style.display=available?'inline-block':'none';
  if(notice){
    var changed=notice.style.display!==(available?'block':'none');
    notice.style.display=available?'block':'none';
    document.getElementById('startupUpdateMessage').textContent=available?document.getElementById('about_update_status').textContent:'';
    if(changed)resizeDialogLayout();
  }
}
if(document.addEventListener)document.addEventListener('DOMContentLoaded',function(){
  resizeDialogLayout();refreshUpdateButton();syncJointInputs();
  window.setTimeout(checkVersionOnAbout,3000);
},false);
if(document.addEventListener){
  document.addEventListener('keydown',blockDialogEnter,true);
  document.addEventListener('keypress',blockDialogEnter,true);
  document.addEventListener('keyup',blockDialogEnter,true);
  document.addEventListener('mouseup',function(event){
    var target=event.target;
    while(target&&String(target.tagName).toLowerCase()!=='button')target=target.parentNode;
    if(!target||target.id!==armedMouseAction)armedMouseAction=null;
  },true);
  document.addEventListener('input',queueSettingsSave,false);
  document.addEventListener('change',queueSettingsSave,false);
  document.addEventListener('click',queueSettingsSave,false);
  document.addEventListener('focusout',function(){if(settingsDirty)queueSettingsSave();},false);
}
window.onresize=function(){resizeDialogLayout(true);};
window.setInterval(function(){if(isNativeFieldEditing())return;resizeDialogLayout();refreshUpdateButton();syncJointInputs();},500);
window.setInterval(syncGadgetNotice,100);
