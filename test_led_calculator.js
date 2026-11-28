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
for(const value of ['', ' ', '1 000', '0x10', '100 мм', '1_000', 'NaN', 'Infinity', '1e999']){
  document.getElementById('LedCutStep').value=value;
  assert.ok(!Number.isFinite(ui.ledReadNumber('LedCutStep')),value);
}
for(const value of ['500', ' 500 ', '500,0', '5e2']){
  document.getElementById('LedCutStep').value=value;
  near(ui.ledReadNumber('LedCutStep'),500);
}
document.getElementById('LedCutStep').value='';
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
function cuts(extra,step,start,count){return c.calculateLedCutOptions({...dimensionBase,...extra},step,start,count);}
assert.equal(cuts({},0).enabled,false);assert.throws(()=>cuts({},-1));assert.throws(()=>cuts({},NaN));
let table=cuts({},500);assert.deepEqual(Array.from(table.items,x=>x.length),[500,1000,1500,2000,2500,3000,3500,4000,4500,5000]);
assert.equal(table.start,1);assert.equal(table.end,10);assert.ok(table.total>10);
const unaffected=cuts({width:1,currentLength:9999,strip:NaN,fixedDimension:'length'},500);
assert.equal(JSON.stringify(table),JSON.stringify(unaffected));
for(const row of table.items){assert.ok(row.pairs.length>1);const ratios=new Set();for(const pair of row.pairs){ratios.add(pair.ratio);near(pair.perimeter,row.length);assert.ok(pair.length>=pair.width);near(pair.length/pair.width,pair.ratio);}}
assert.ok(table.items[1].pairs.length>=5);
let page2=cuts({},500,11);assert.equal(page2.items[0].length,5500);assert.equal(page2.items.at(-1).length,10000);
let last=cuts({},500,100000);assert.equal(last.end,last.total);assert.ok(last.items.length<=10);
let decimal=cuts({},16.5);near(decimal.items[0].length,16.5);near(decimal.items[1].length,33);
assert.equal(cuts({},1000000).items.length,0);
for(const mode of [9,10,11])for(const closed of [false,true]){
 const r=cuts({mode,closed,width:NaN,currentLength:NaN,strip:NaN},500);
 for(const row of r.items)for(const pair of row.pairs){near(pair.perimeter,row.length);if(mode===9)near(pair.width,pair.length);}
}
for(const [id,value] of Object.entries(values))fields[id].value=value;
fields.mode.selectedIndex=11;fields.LedMidline.checked=true;
document.getElementById('LedCutStep').value='500';fields.LedLength.value='987';fields.LedGap.value='0';
ui.updateLedCalculator();const firstBeforeCut=[fields.shirina.value,fields.dlinna.value];
assert.equal(fields.ledDesiredLengthRow.style.display,'none');assert.equal(fields.ledBoxSizeTable.style.display,'none');assert.equal(fields.LedApply.disabled,true);
assert.ok(fields.ledCutTable.innerHTML.includes('LedPair_2_0'));
assert.equal(ui.chooseLedCutPair(2,3),true);assert.equal(fields.LedApply.disabled,false);
const selected=ui.updateLedCalculator();near(selected.perimeter,1000);assert.notEqual(selected.width,200);assert.notEqual(selected.length,300);
fields.LedLength.value='12345';fields.shirina.value='600';fields.dlinna.value='700';ui.updateLedCalculator();near(ui.updateLedCalculator().width,selected.width);
assert.equal(fields.LedLength.value,'12345');assert.equal(ui.moveLedCutPage(1),true);assert.equal(ui.ledCutStart,11);near(ui.updateLedCalculator().width,selected.width);
assert.equal(ui.chooseLedCutPair(12,0),true);near(ui.updateLedCalculator().perimeter,6000);assert.equal(fields.shirina.value,'600');assert.equal(fields.dlinna.value,'700');
assert.equal(ui.applyLedSize(),true);near(Number(fields.shirina.value),ui.updateLedCalculator().width,.001);
fields.LedCutStep.value='16,5';ui.updateLedCalculator();assert.equal(fields.LedApply.disabled,true);assert.equal(ui.ledCutStart,1);
assert.equal(ui.chooseLedCutPair(60,1),true);near(ui.updateLedCalculator().perimeter,990);assert.equal(ui.chooseLedCutPair(1000000,0),false);
fields.LedCutStep.value='';fields.LedLength.value='1000';ui.updateLedCalculator();assert.equal(fields.ledCutOptions.style.display,'none');assert.equal(fields.ledDesiredLengthRow.style.display,'');
fields.LedCutStep.value='-5';ui.updateLedCalculator();assert.equal(fields.LedApply.disabled,true);
console.log('Full cut-multiple table, independent size pairs, proportional variety, decimal pitch, all pages, selection and explicit apply passed.');
