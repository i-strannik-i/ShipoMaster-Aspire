const fs=require('fs'),vm=require('vm'),assert=require('assert/strict');
const nodes={bottomDock:{offsetHeight:210},update_available:{value:'0'},InstallUpdate:{style:{}},about_update_status:{},CheckUpdate:{click(){checks++}}};
let checks=0;const page={style:{}},body={style:{}},header={offsetHeight:110},tabs={offsetHeight:40};
const document={documentElement:{clientHeight:790},addEventListener(){},getElementById(id){return nodes[id]},getElementsByClassName(name){return ({header:[header],body:[body],tabs:[tabs],page:[page]})[name]}};
const context=vm.createContext({document,window:{setInterval(){},setTimeout(fn){fn()}}});vm.runInContext(fs.readFileSync('dialog_ui.js','utf8'),context);
context.resizeDialogLayout();assert.equal(page.style.height,'auto');assert.equal(page.style.top,'73px');assert.equal(page.style.bottom,'238px');
document.documentElement.clientHeight=1100;context.resizeDialogLayout();assert.equal(page.style.height,'auto');
nodes.bottomDock.offsetHeight=360;context.resizeDialogLayout();assert.equal(page.style.bottom,'388px');
// Native IE may keep clientHeight at the opening size. CSS anchors must
// remain live, and an explicit resize may update wrapped header/tab sizes
// while a text field retains focus and value.
context.document.activeElement={tagName:'INPUT',type:'text',value:'300'};
tabs.offsetHeight=80;context.window.onresize();assert.equal(page.style.top,'113px');assert.equal(context.document.activeElement.value,'300');
context.document.activeElement={tagName:'BODY'};tabs.offsetHeight=40;context.resizeDialogLayout();
context.checkVersionOnAbout();context.checkVersionOnAbout();assert.equal(checks,1);
context.refreshUpdateButton();assert.equal(nodes.InstallUpdate.style.display,'none');nodes.update_available.value='1';context.refreshUpdateButton();assert.equal(nodes.InstallUpdate.style.display,'inline-block');
const html=fs.readFileSync('ShipoMaster_Aspire.html','utf8');assert.ok(html.indexOf('id="cageActions"')>html.indexOf('id="bottomDock"'));assert.ok(html.includes('bottom:18px'));assert.ok(!html.includes('height:425px'));assert.ok(!html.includes('height:300px'));assert.ok(html.includes('mailto:strannik.rvs@yandex.ru'));for(const id of ['CheckUpdate','InstallUpdate'])assert.ok(html.includes('class="LuaButton" id="'+id+'"'));
console.log('Dialog resize, bottom dock and update controls: passed.');

// Save the final value after rapid edits; clicking the hidden callback must not loop.
const pending=new Map(),events={};let timer=0,saves=0;
const saveDocument={...document,addEventListener(name,fn){events[name]=fn},getElementById(id){return id==='SaveSettings'?{click(){saves++;events.click({target:{id:'SaveSettings'}})}}:nodes[id]}};
const saveContext=vm.createContext({document:saveDocument,window:{setInterval(){},setTimeout(fn){pending.set(++timer,fn);return timer},clearTimeout(id){pending.delete(id)}}});
vm.runInContext(fs.readFileSync('dialog_ui.js','utf8'),saveContext);
events.input({target:{id:'shirina'}});events.change({target:{id:'joint_locks'}});assert.equal(pending.size,1);
const run=[...pending.values()][0];pending.clear();run();assert.equal(saves,1);assert.equal(pending.size,0);
console.log('Settings debounce and callback recursion guard: passed.');

// Opening a SELECT never schedules Lua callbacks. Pending saves wait until blur.
events.click({type:'click',target:{id:'mode',tagName:'SELECT'}});assert.equal(pending.size,0);
events.input({type:'input',target:{id:'shirina',tagName:'INPUT'}});
saveDocument.activeElement={id:'mode',tagName:'SELECT'};
const before=saves;const deferred=[...pending.values()][0];pending.clear();deferred();
assert.equal(saves,before);assert.equal(saveContext.settingsDirty,true);
const oldHeight=page.style.height;saveDocument.documentElement.clientHeight+=80;
saveContext.resizeDialogLayout();assert.equal(page.style.height,oldHeight);
saveDocument.activeElement={tagName:'BODY'};events.focusout();
const afterBlur=[...pending.values()][0];pending.clear();afterBlur();
assert.equal(saves,before+1);assert.equal(saveContext.settingsDirty,false);
console.log('Native SELECT: no click autosave, pending save deferred, layout paused, saved after blur.');

// Pauses between digits must not invoke Lua or change focus/value.
const field={id:'shirina',tagName:'INPUT',type:'text',value:''};
saveDocument.activeElement=field;const countBeforeTyping=saves;
for(const digit of ['3','0','0']){
  field.value+=digit;events.input({type:'input',target:field});
  const tick=[...pending.values()][0];pending.clear();tick();
  assert.equal(saves,countBeforeTyping);assert.equal(saveDocument.activeElement,field);
}
assert.equal(field.value,'300');
saveDocument.activeElement={tagName:'BODY'};events.focusout();
const finalSave=[...pending.values()][0];pending.clear();finalSave();
assert.equal(saves,countBeforeTyping+1);
console.log('Numeric typing: 3, pause, 0, pause, 0 retained focus and saved after blur.');

// A pending native callback must never steal focus from Tool Database.
events.input({type:'input',target:field});assert.equal(pending.size,1);
events.click({type:'click',target:{id:'KerfToolPicker',tagName:'BUTTON',className:'ToolPicker'}});
assert.equal(pending.size,0);assert.equal(saveContext.settingsDirty,false);
console.log('Tool Database modal: pending autosave cancelled.');

// Native default-button activation and keyboard/programmatic clicks cannot
// invoke a creation action. A left mouse press arms exactly one action.
nodes.MouseActionTicket={value:''};let mouseRuns=0,blurred=0;
nodes.MouseRun={click(){assert.ok(['Create','CageCreate','BoxAssembly'].includes(nodes.MouseActionTicket.value));mouseRuns++;nodes.MouseActionTicket.value='';}};
const cutField={id:'LedCutStep',tagName:'INPUT',value:'500',blur(){blurred++;}};
for(const type of ['keydown','keypress','keyup']){
 let cancelled=false,stopped=false;
 events[type]({type,key:'Enter',keyCode:13,target:cutField,preventDefault(){cancelled=true},stopImmediatePropagation(){stopped=true}});
 assert.equal(cancelled,true);assert.equal(stopped,true);assert.equal(cutField.value,'500');
}
assert.equal(blurred,1);assert.equal(mouseRuns,0);
assert.equal(saveContext.runMouseAction({},'Create'),false);assert.equal(mouseRuns,0);
saveContext.armMouseAction({which:1,button:0},'Create');
events.keydown({type:'keydown',key:'Enter',keyCode:13,target:cutField,preventDefault(){},stopImmediatePropagation(){}});
saveContext.runMouseAction({},'Create');assert.equal(mouseRuns,0);
for(const action of ['Create','CageCreate','BoxAssembly']){
 saveContext.armMouseAction({which:1,button:0},action);saveContext.runMouseAction({},action);assert.equal(nodes.MouseActionTicket.value,'');
 saveContext.runMouseAction({},action);
 assert.ok(html.includes('class="MouseAction" id="'+action+'"'));
 assert.ok(!html.includes('class="LuaButton" id="'+action+'"'));
}
assert.equal(mouseRuns,3);
saveContext.armMouseAction({which:3,button:2},'Create');saveContext.runMouseAction({},'Create');assert.equal(mouseRuns,3);
console.log('Enter/numpad Enter cancelled; typing preserved; keyboard and unarmed clicks blocked; left mouse actions execute once.');

// Auto mode displays values but protects them from manual edits; disabling
// auto restores editing without overwriting any calculated field value.
nodes.auto_joints={checked:true};
for(const id of ['count_mode','DlinaShipa','KolPoVisote','KolPoDlinne','KolPoShirine'])nodes[id]={value:'11'};
context.syncJointInputs();
for(const id of ['count_mode','DlinaShipa','KolPoVisote','KolPoDlinne','KolPoShirine'])assert.equal(nodes[id].disabled,true);
nodes.auto_joints.checked=false;context.syncJointInputs();
for(const id of ['count_mode','DlinaShipa','KolPoVisote','KolPoDlinne','KolPoShirine']){assert.equal(nodes[id].disabled,false);assert.equal(nodes[id].value,'11');}
console.log('Automatic joint counts lock manual controls; manual mode restores editing.');
