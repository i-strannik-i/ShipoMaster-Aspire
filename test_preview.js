const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const names = ['Простой','Простой с перегородками','С дном в пазы','С дном в пазы с перегородками','Шип-паз под крышку','Книжка с прорезями','Прямоугольник с прорезями','Дно и крышка в пазы','Изогнутая крышка','Круглая коробка','Овальная — эллипс','Овальная — прямые боковины'];
for (const mount of [0,1,2]) for (const bottom of [false,true]) for (let mode = 0; mode < names.length; mode++) {
  const fields = {};
  const document = {
    readyState: 'loading', addEventListener() {},
    getElementById(id) { return fields[id] ||= {value:'', checked:false, style:{}}; }
  };
  Object.assign(document.getElementById('mode'), {
    value: String(mode), selectedIndex:mode, options:names.map(text=>({text}))
  });
  Object.assign(document.getElementById('roof_mount'), {value:String(mount),selectedIndex:mount,options:[{text:'С отступом в закрытые пазы торцов'},{text:'Накладная с фиксаторами'},{text:'Несквозные пропилы (как на фото)'}]});
  for (const [id,value] of Object.entries({dlinna:200,shirina:100,visota:100,dMaterial:4,DMaterialDna:4,RoofRadius:50,RoofThickness:4,BendFactor:0.5,RoofInset:8,RoofOverhang:8,dFreza:4,KerfRemaining:0.6,KerfTolerance:0.2,KerfMinWeb:1}))
    document.getElementById(id).value=String(value);
  document.getElementById('bottom_in_grooves').checked=bottom;
  const context = vm.createContext({document,window:{setInterval(){}}});
  vm.runInContext(fs.readFileSync('preview.js','utf8'), context);
  context.updateDimensions();
  // Native SELECT retains focus until commit: commit must still update the form.
  context.isNativeFieldEditing=()=>true;
  const oldDiameter=fields.shirina.value;
  let blurred=false;context.commitModeSelection({blur(){blurred=true;}});
  assert.equal(blurred,true);
  assert.equal(fields.lengthRow.style.display,mode===9?'none':'');
  assert.equal(fields.widthLabel.textContent,mode===9?'Наружный диаметр, мм':'Ширина, мм');
  assert.equal(fields.shirina.value,oldDiameter);
  assert.equal(fields.pressFitLocks.style.display,'');
  assert.equal(fields.roundSeamNote.style.display,mode>=9?'':'none');
  assert.equal(fields.bottomOffsetLabel.textContent,mode>=9?'Наружная перемычка у пазов, мм':'Отступ дна от нижнего края, мм');
  if(mode>=9&&bottom){
    assert.ok(fields.previewCaption.textContent.includes('Закрытые пазы в дне и крышке; шипы на стенке'));
    assert.equal(fields.bottomGrooveLabel.textContent,'Закрытые пазы в дне и крышке');
  }
  // Aspire may consume onchange: mode polling must still commit while focused.
  context.renderedModeLabel='previous mode';context.pollAssemblyPreview();
  assert.equal(context.renderedModeLabel,names[mode]);
  assert.equal(fields.lengthRow.style.display,mode===9?'none':'');
  context.isNativeFieldEditing=()=>false;
  assert.equal(fields.wallGrooveRow.style.display,mode>=9?'none':'');
  document.getElementById('walls_in_grooves').checked=true;context.updateDimensions();
  assert.equal(fields.wallBridgeRow.style.display,mode>=9?'none':'');
  if(mode>=9)assert.equal(fields.bottomOffsetRow.style.display,bottom?'':'none');
  fields.walls_in_grooves.checked=false;context.updateDimensions();
  assert.equal(fields.wallBridgeRow.style.display,'none');
  assert.ok(fields.assemblyPreview.innerHTML.includes('aria-label="'+names[mode]+'"'));
  assert.ok(!/NaN|Infinity/.test(fields.assemblyPreview.innerHTML));
  if(mode===8){assert.ok(fields.roofSummary.textContent.includes((mount===1?216:200)+' × '));assert.ok(fields.previewCaption.textContent.includes(mount===2?'Несквозные':mount===1?'Накладная':'С отступом'));}
  assert.equal(fields.radiusRow.style.display, mode===8?'':'none');
  assert.equal(fields.bottomGrooveRow.style.display,mode>=8&&mode<=11?'':'none');
  assert.equal(fields.bottomOffsetRow.style.display,([2,3,7].includes(mode)||((mode>=8&&mode<=11)&&bottom))?'':'none');
  if(mode===8&&mount===2){assert.ok(fields.kerfSummary.textContent.includes('3.400'));assert.ok(fields.kerfDiagram.innerHTML.includes('остаток 0.600'));}
  if(mode>=8&&mode<=11){
    const lengths={};
    for(const pattern of [2,1,0,2]){
      const originalMount=fields.roof_mount.selectedIndex;
      assert.equal(context.chooseCutPattern(pattern),true);
      assert.equal(fields.roof_mount.selectedIndex,originalMount,'Cut choice must not change fastening');
      assert.equal(fields.roof_cut_type.value,String(pattern));
      assert.equal(fields.roof_hinge.checked,pattern===1);
      assert.ok(fields[['CutNone','CutThrough','CutBlind'][pattern]].className.includes('chosen'));
      assert.equal(fields.kerfSettings.style.display,pattern===2?'block':'none');
      assert.equal(fields.hingeCommonSettings.style.display,pattern===1?'block':'none');
      if(mode>=9){
        const length=fields.previewCaption.textContent.match(/Развёртка стенки ≈ ([0-9.]+)/)[1];
        lengths[pattern]=Number(length);
      }
    }
    if(mode>=9){
      assert.equal(lengths[0],lengths[1]);
      assert.ok(lengths[2]>lengths[1],'Kerfed skin and intact seam use their own neutral references');
      fields.kerf_auto_remaining.checked=false;fields.KerfRemaining.value='1';
      fields.shirina.value='300';fields.dlinna.value='400';
      fields.kerf_same_tool.checked=false;fields.KerfToolDiameter.value='6';fields.kerf_tool_type.value='1';
      context.updateDimensions();
      assert.equal(fields.KerfRemaining.value,'1');
      assert.ok(fields.kerfSummary.textContent.includes('Ball Nose Ø6'));
      assert.ok(fields.kerfSummary.textContent.includes('остаток 1.000'));
      assert.equal(fields.dFreza.value,'4');
      fields.dFreza.value='3';fields.dMaterial.value='3';fields.bottom_in_grooves.checked=true;
      fields.Zazor.value='0';context.applyMinimumSlotAllowance();assert.equal(fields.Zazor.value,'0.05');
      fields.Zazor.value='0.2';context.applyMinimumSlotAllowance();assert.equal(fields.Zazor.value,'0.2');
      fields.dFreza.value='4';context.applyMinimumSlotAllowance();assert.equal(fields.Zazor.value,'0.55');

    }
  }else assert.equal(context.chooseCutPattern(2),false);
}
console.log('Preview: all twelve modes, three roof variants and bottom checkbox passed (numeric Aspire option values).');
