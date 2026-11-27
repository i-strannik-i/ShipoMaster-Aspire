const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const script=fs.readFileSync('led_calculator.js','utf8'),c=vm.createContext({});vm.runInContext(script,c);
const base={mode:11,width:200,currentLength:300,thickness:3,cutter:3,closed:true,bridge:5,allowance:.05,
  strip:1000,gap:10,offset:0,stripThickness:6,lineDepth:3,stripWidth:13,height:40,panelThickness:3};
function calc(extra={}){return c.calculateLedBox({...base,...extra});}
function near(a,b,t=1e-7){assert.ok(Math.abs(a-b)<t,`${a} != ${b}`);}
near(calc().length,200+(1010-Math.PI*(200-2*(5+.05+1.5+3+3)))/2);
near(calc({thickness:6}).length-calc().length,3*Math.PI);
near(calc({stripThickness:0,lineDepth:0}).length+3*Math.PI,calc().length);
near(calc({offset:2}).length-calc().length,2*Math.PI);
near(calc({stripWidth:14}).length,calc().length);
near(calc({mode:9}).width,1010/Math.PI+2*(5+.05+1.5+3+3));
near(calc({mode:9,thickness:6}).width-calc({mode:9}).width,6);
for(const mode of [9,10,11])for(const closed of [false,true])for(const width of [200,400]){
  const r=calc({mode,closed,width});near(r.perimeter,1010);if(mode!==9)near(r.width,width);
  if(mode!==9){const reverse=calc({mode,closed,width:NaN,currentLength:r.length,fixedDimension:'length'});near(reverse.width,width);near(reverse.perimeter,1010);}
}
for(const extra of [{strip:0},{strip:NaN},{stripWidth:35},{stripThickness:2,lineDepth:3},{cutter:4},{mode:8},{width:0},{mode:10,strip:30},{mode:9,strip:100000}])assert.throws(()=>calc(extra));

const fields={},events={};let saves=0,updates=0;
const document={getElementById(id){return fields[id]||(fields[id]={value:'',checked:false,textContent:'',className:'',style:{}})},addEventListener(n,f){events[n]=f}};
const ui=vm.createContext({document,window:{setInterval(){}},queueSettingsSave(){saves++},updateDimensions(){updates++}});
vm.runInContext(script,ui);
const values={shirina:'200',dlinna:'300',dMaterial:'3',dFreza:'3',SmeshenieDno:'5',Zazor:'0,05',LedLength:'1000',LedGap:'10',LedThickness:'6',LedWidth:'13',LedOffset:'0',LedLine:'3',visota:'40',DMaterialDna:'3'};
for(const [id,value] of Object.entries(values))document.getElementById(id).value=value;
Object.assign(document.getElementById('mode'),{selectedIndex:11,value:'11'});document.getElementById('bottom_in_grooves').checked=true;document.getElementById('bottom_same').checked=true;document.getElementById('LedMidline').checked=true;
events.DOMContentLoaded();assert.equal(fields.LedApply.disabled,false);assert.equal(fields.dlinna.value,'300');assert.equal(saves,0);
fields.LedLength.value='1200';events.input();assert.equal(fields.dlinna.value,'300');assert.equal(saves,0);
fields.shirina.value='250';const expected=ui.updateLedCalculator();ui.applyLedSize();near(Number(fields.dlinna.value),expected.length,.00051);near(Number(fields.shirina.value),250);assert.equal(saves,1);assert.equal(updates,1);
const original={width:fields.shirina.value,length:fields.dlinna.value},saveCount=saves;
fields.LedBoxWidth.value='220';events.input({target:{id:'LedBoxWidth'}});
assert.equal(fields.LedBoxWidth.value,'220');assert.notEqual(fields.LedBoxLength.value,original.length);
assert.equal(fields.shirina.value,original.width);assert.equal(fields.dlinna.value,original.length);assert.equal(saves,saveCount);
fields.LedBoxLength.value='500';events.input({target:{id:'LedBoxLength'}});
assert.equal(fields.LedBoxLength.value,'500');assert.notEqual(fields.LedBoxWidth.value,'220');
near(ui.updateLedCalculator().perimeter,1210);assert.equal(ui.ledFixedSize,'length');
fields.dMaterial.value='4';events.input({target:{id:'dMaterial'}});assert.equal(fields.LedBoxLength.value,'500');near(ui.updateLedCalculator().perimeter,1210);
ui.applyLedSize();near(Number(fields.dlinna.value),500);near(Number(fields.shirina.value),Number(fields.LedBoxWidth.value),.001);
fields.LedBoxWidth.value='';events.input({target:{id:'LedBoxWidth'}});assert.equal(fields.LedApply.disabled,true);assert.equal(ui.applyLedSize(),false);
for(const value of ['2','20','200']){fields.LedBoxWidth.value=value;events.input({target:{id:'LedBoxWidth'}});assert.equal(fields.LedBoxWidth.value,value);}
assert.equal(fields.LedApply.disabled,false);fields.dMaterial.value='3';
fields.LedMidline.checked=false;fields.LedLine.value='1,2';near(ui.ledFormOptions().lineDepth,1.2);assert.equal(fields.LedLine.readOnly,false);
fields.LedWidth.value='100';ui.updateLedCalculator();assert.equal(fields.LedApply.disabled,true);const previous=fields.dlinna.value;assert.equal(ui.applyLedSize(),false);assert.equal(fields.dlinna.value,previous);
fields.LedWidth.value='13';fields.mode.selectedIndex=9;ui.applyLedSize();assert.equal(fields.dlinna.value,previous);assert.notEqual(fields.shirina.value,'250');
fields.mode.selectedIndex=2;ui.updateLedCalculator();assert.equal(fields.LedApply.disabled,true);
console.log('LED calculator: bidirectional width/length, fixed strip perimeter, shape inversion, thickness, live sources, typing and explicit apply passed.');

const dimensionBase={...base,gap:0,offset:1,currentLength:400};
function cuts(extra,step){return c.calculateLedCutOptions({...dimensionBase,...extra},step);}
assert.equal(cuts({},0).enabled,false);assert.throws(()=>cuts({},-1));assert.throws(()=>cuts({},NaN));
let cut=cuts({strip:NaN},25);assert.equal(cut.exact,false);
near(cut.requiredStrip,c.ledOuterPerimeter(11,200,400)-2*Math.PI*(6.55+3+1+3));
assert.deepEqual(Array.from(cut.items,x=>x.length),[925,950]);
assert.deepEqual(Array.from(cuts({strip:99999},25).items,x=>x.length),[925,950]);
for(const item of cut.items)for(const v of item.variants){assert.ok(v.result);near(v.result.perimeter,item.length);near(v.fixedDimension==='width'?v.result.width:v.result.length,v.fixedDimension==='width'?200:400);}
const exactLength=c.calculateLedBox({...dimensionBase,strip:1000}).length;
cut=cuts({currentLength:exactLength},500);assert.equal(cut.exact,true);assert.equal(cut.segments,2);
assert.deepEqual(Array.from(cut.items,x=>x.length),[500,1500]);
const decimalLength=c.calculateLedBox({...dimensionBase,strip:990}).length;
assert.equal(cuts({currentLength:decimalLength},16.5).exact,true);
assert.equal(cuts({currentLength:exactLength},.1).exact,true);
cut=cuts({},2000);assert.equal(cut.items[0].variants.length,0);assert.ok(cut.items[0].error);
cut=cuts({width:74.578,currentLength:500,strip:NaN},500);
assert.ok(cut.items[0].variants[0].result);near(cut.items[0].variants[0].result.length,250,.001);
assert.equal(cut.items[0].variants[1].result,null);assert.ok(cut.items[1].variants[1].result);
for(const mode of [9,10,11])for(const fixedDimension of ['width','length']){
 const r=cuts({mode,fixedDimension,strip:NaN},25);
 for(const item of r.items)for(const v of item.variants){assert.ok(v.result);near(v.result.perimeter,item.length);}
}
for(const [id,value] of Object.entries(values))fields[id].value=value;
fields.mode.selectedIndex=11;fields.LedMidline.checked=true;
document.getElementById('LedCutStep').value='25';fields.LedLength.value='987';fields.LedGap.value='0';
ui.updateLedCalculator();const firstBeforeCut=[fields.shirina.value,fields.dlinna.value];
const cutWidth=fields.LedBoxWidth.value,cutLength=fields.LedBoxLength.value;
fields.LedLength.value='12345';ui.updateLedCalculator();assert.equal(fields.LedBoxWidth.value,cutWidth);assert.equal(fields.LedBoxLength.value,cutLength);
assert.equal(fields.ledDesiredLengthRow.style.display,'none');assert.equal(fields.LedApply.disabled,true);assert.equal(ui.applyLedSize(),false);
assert.equal(ui.chooseLedCut('upper','width'),true);assert.equal(fields.LedLength.value,'12345');assert.equal(fields.LedApply.disabled,false);
assert.deepEqual([fields.shirina.value,fields.dlinna.value],firstBeforeCut);
near(ui.updateLedCalculator().requiredStrip,750,.002);assert.equal(ui.applyLedSize(),true);
fields.LedCutStep.value='16,5';ui.updateLedCalculator();assert.equal(fields.LedApply.disabled,true);
const lengthBeforeWidthChoice=fields.LedBoxLength.value;
assert.equal(ui.chooseLedCut('lower','length'),true);assert.equal(fields.LedBoxLength.value,Number(lengthBeforeWidthChoice).toFixed(3));assert.equal(fields.LedApply.disabled,false);
fields.LedCutStep.value='';fields.LedLength.value='1000';ui.updateLedCalculator();assert.equal(fields.ledCutOptions.style.display,'none');assert.equal(fields.ledDesiredLengthRow.style.display,'');
fields.LedCutStep.value='-5';ui.updateLedCalculator();assert.equal(fields.LedApply.disabled,true);
console.log('Cut pitch derives from box dimensions, ignores desired strip length, offers both dimension changes and applies only selected feasible sizes.');
