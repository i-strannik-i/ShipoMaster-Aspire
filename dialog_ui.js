/* ES5: Aspire uses the Windows embedded HTML dialog. */
var aboutVersionChecked=false;
var settingsSaveTimer=null;
var settingsDirty=false;
function isNativeFieldEditing(){
  var el=document.activeElement;if(!el)return false;
  var tag=String(el.tagName).toLowerCase(),type=String(el.type||'text').toLowerCase();
  return tag==='select'||tag==='textarea'||tag==='input'&&(type==='text'||type==='number'||type==='search');
}
function queueSettingsSave(event){
  if(event&&event.target&&event.target.id==='SaveSettings')return;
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
    if(isNativeFieldEditing())return;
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
function showUpdateChecking(){document.getElementById('about_update_status').textContent='Проверяем новую версию на GitHub…';}
function checkVersionOnAbout(){if(aboutVersionChecked)return;aboutVersionChecked=true;showUpdateChecking();window.setTimeout(function(){document.getElementById('CheckUpdate').click();},30);}
function refreshUpdateButton(){var value=document.getElementById('update_available');if(value)document.getElementById('InstallUpdate').style.display=value.value==='1'?'inline-block':'none';}
if(document.addEventListener)document.addEventListener('DOMContentLoaded',function(){resizeDialogLayout();refreshUpdateButton();},false);
if(document.addEventListener){
  document.addEventListener('input',queueSettingsSave,false);
  document.addEventListener('change',queueSettingsSave,false);
  document.addEventListener('click',queueSettingsSave,false);
  document.addEventListener('focusout',function(){if(settingsDirty)queueSettingsSave();},false);
}
window.onresize=function(){resizeDialogLayout(true);};
window.setInterval(function(){if(isNativeFieldEditing())return;resizeDialogLayout();refreshUpdateButton();},500);
