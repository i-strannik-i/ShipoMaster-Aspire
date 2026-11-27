/* ES5, native Aspire HTML dialog. Distances are millimetres. */
var ledFixedSize='width',ledSizeSource=null;
function ledEllipsePerimeter(width,length){
  var a=width/2,b=length/2,n=1024,h=Math.PI/(2*n),sum=a+b;
  for(var i=1;i<n;i++){
    var u=i*h,v=Math.sqrt(a*a*Math.sin(u)*Math.sin(u)+b*b*Math.cos(u)*Math.cos(u));
    sum+=(i%2?4:2)*v;
  }
  return 4*h*sum/3;
}
function ledOuterPerimeter(mode,width,length){
  if(mode===9)return Math.PI*width;
  if(mode===10)return ledEllipsePerimeter(width,length);
  return 2*Math.abs(width-length)+Math.PI*Math.min(width,length);
}
function calculateLedBox(o){
  if(o.mode!==9&&o.mode!==10&&o.mode!==11)throw new Error('Выберите на вкладке «Параметры» круглую коробку или один из двух овалов.');
  function positive(x,name){if(!isFinite(x)||x<=0)throw new Error('Укажите '+name+' больше нуля.');}
  function nonnegative(x,name){if(!isFinite(x)||x<0)throw new Error('Укажите '+name+' не меньше нуля.');}
  if(o.mode!==9&&o.fixedDimension==='length')positive(o.currentLength,'длину коробки');else positive(o.width,'ширину / диаметр');
  positive(o.thickness,'толщину материала');positive(o.cutter,'диаметр фрезы');positive(o.strip,'длину ленты');
  nonnegative(o.gap,'промежуток между концами ленты');nonnegative(o.offset,'отступ ленты от стенки');nonnegative(o.allowance,'прибавку к пазу');
  nonnegative(o.stripThickness,'толщину ленты');nonnegative(o.lineDepth,'положение линии расчёта');
  positive(o.stripWidth,'ширину ленты');positive(o.height,'высоту коробки');positive(o.panelThickness,'толщину дна и крышки');
  var clearHeight=o.height-2*o.panelThickness;
  if(o.stripWidth>clearHeight)throw new Error('Лента шириной '+o.stripWidth+' мм не помещается между дном и крышкой: доступно '+ledMM(clearHeight)+' мм. Увеличьте высоту на вкладке «Параметры».');
  if(o.lineDepth>o.stripThickness)throw new Error('Линия расчёта должна находиться в пределах толщины ленты.');
  if(o.closed){nonnegative(o.bridge,'наружную перемычку');if(o.bridge<Math.max(2,o.cutter))throw new Error('Перемычка на вкладке «Параметры» должна быть не меньше диаметра фрезы и 2 мм.');}
  var slotStock=o.closed?o.thickness:o.panelThickness,minimumAllowance=Math.max(0,(o.cutter+.1-slotStock)/2);
  if(o.allowance<minimumAllowance-.000001)throw new Error('На вкладке «Параметры» нужна прибавка к пазу не меньше '+ledMM(minimumAllowance)+' мм с каждой стороны для выбранной фрезы.');
  var edge=o.closed?o.bridge+o.allowance+o.cutter/2:0;
  var inset=edge+o.thickness+o.offset+o.lineDepth,target=o.strip+o.gap;
  var width=o.width,length=o.currentLength;
  if(o.mode===9){width=target/Math.PI+2*inset;length=width;}
  else{
    var low=.001,high=10000,solveWidth=o.fixedDimension==='length';
    function perimeter(value){return ledOuterPerimeter(o.mode,solveWidth?value:width,solveWidth?length:value)-2*Math.PI*inset;}
    if(target<=perimeter(low)||target>perimeter(high))throw new Error('При этом размере длина ленты не даёт второй размер в пределах 10000 мм. Измените размер коробки или длину ленты.');
    for(var i=0;i<60;i++){var mid=(low+high)/2;if(perimeter(mid)<target)low=mid;else high=mid;}
    if(solveWidth)width=(low+high)/2;else length=(low+high)/2;
  }
  if(width>10000||length>10000)throw new Error('Размер коробки превышает 10000 мм.');
  var small=Math.min(width,length)/2,large=Math.max(width,length)/2;
  var outerRadius=o.mode===10?small*small/large:small;
  var innerRadius=outerRadius-edge-o.thickness;
  if(innerRadius<=2*Math.max(o.thickness,o.cutter))throw new Error('Для этой длины ленты и ширины радиус слишком мал под материал и фрезу. Измените ширину или длину ленты.');
  if(innerRadius<=o.offset+o.stripThickness)throw new Error('Толщина ленты и подложки больше доступного внутреннего радиуса.');
  var sourceWidth=o.sourceWidth===undefined?o.width:o.sourceWidth;
  var current=o.mode===9?sourceWidth:o.sourceLength===undefined?o.currentLength:o.sourceLength;
  var currentP=isFinite(sourceWidth)&&sourceWidth>0&&isFinite(current)&&current>0?ledOuterPerimeter(o.mode,sourceWidth,current)-2*Math.PI*inset:null;
  return {width:width,length:length,perimeter:ledOuterPerimeter(o.mode,width,length)-2*Math.PI*inset,
    target:target,currentPerimeter:currentP,wallInset:edge,innerInset:inset,clearHeight:clearHeight,field:o.mode===9?'shirina':'dlinna'};
}
function ledReadNumber(id){
  var el=document.getElementById(id),s=el?String(el.value).replace(/\s/g,'').replace(',','.') : '';
  return s===''?NaN:Number(s);
}
function ledSourceSignature(){return document.getElementById('mode').selectedIndex+'|'+document.getElementById('shirina').value+'|'+document.getElementById('dlinna').value;}
function ledSyncSizeFields(mode){
  var signature=ledSourceSignature(),w=document.getElementById('LedBoxWidth'),l=document.getElementById('LedBoxLength');
  if(signature!==ledSizeSource){
    w.value=document.getElementById('shirina').value;l.value=document.getElementById('dlinna').value;
    ledSizeSource=signature;ledFixedSize='width';
  }
  w.readOnly=mode===9&&!(ledCutStep()>0);
  var row=document.getElementById('ledBoxLengthRow');if(row)row.style.display=mode===9?'none':'';
  var label=document.getElementById('ledBoxWidthLabel');if(label)label.textContent=mode===9?'Наружный диаметр, мм':'Ширина коробки, мм';
}
function ledFormOptions(){
  var select=document.getElementById('mode'),index=select.selectedIndex;
  if(!(index>=0))index=parseInt(select.value,10);
  ledSyncSizeFields(index);
  var stripThickness=ledReadNumber('LedThickness'),auto=document.getElementById('LedMidline').checked;
  var depth=document.getElementById('LedLine');depth.readOnly=auto;
  var row=document.getElementById('ledLineRow');if(row)row.style.display=auto?'none':'';
  if(auto)depth.value=isFinite(stripThickness)?String(stripThickness/2):'';
  return {mode:index,width:ledReadNumber('LedBoxWidth'),currentLength:ledReadNumber('LedBoxLength'),fixedDimension:ledFixedSize,
    sourceWidth:ledReadNumber('shirina'),sourceLength:ledReadNumber('dlinna'),
    thickness:ledReadNumber('dMaterial'),cutter:ledReadNumber('dFreza'),closed:document.getElementById('bottom_in_grooves').checked,
    bridge:ledReadNumber('SmeshenieDno'),allowance:ledReadNumber('Zazor'),strip:ledReadNumber('LedLength'),
    gap:ledReadNumber('LedGap'),offset:ledReadNumber('LedOffset'),stripThickness:stripThickness,lineDepth:ledReadNumber('LedLine'),
    stripWidth:ledReadNumber('LedWidth'),height:ledReadNumber('visota'),panelThickness:document.getElementById('bottom_same').checked?ledReadNumber('dMaterial'):ledReadNumber('DMaterialDna')};
}
function ledMM(n){return n.toFixed(3).replace(/0+$/,'').replace(/\.$/,'').replace('.',',');}
function ledCopy(o){var copy={};for(var k in o)if(Object.prototype.hasOwnProperty.call(o,k))copy[k]=o[k];return copy;}
function calculateLedFromDimensions(o){
  if(!isFinite(o.width)||o.width<=0||o.mode!==9&&(!isFinite(o.currentLength)||o.currentLength<=0))throw new Error('Укажите положительные ширину и длину коробки.');
  var edge=o.closed?o.bridge+o.allowance+o.cutter/2:0;
  var p=ledOuterPerimeter(o.mode,o.width,o.mode===9?o.width:o.currentLength)-2*Math.PI*(edge+o.thickness+o.offset+o.lineDepth);
  var candidate=ledCopy(o);candidate.strip=p-o.gap;candidate.fixedDimension='width';
  var r=calculateLedBox(candidate);r.requiredStrip=candidate.strip;return r;
}
function calculateLedCutOptions(o,step){
  if(!isFinite(step)||step<0)throw new Error('Кратность реза должна быть не меньше нуля; 0 — не учитывать.');
  if(step===0)return {enabled:false,exact:true,items:[]};
  var base=calculateLedFromDimensions(o),required=base.requiredStrip;
  // Editable dimensions are rounded to 0.001 mm on transfer to Aspire.
  var q=required/step,n=Math.round(q),exact=n>=1&&Math.abs(required-n*step)<=Math.min(.002,step/100);
  var counts=[exact?n-1:Math.floor(q),exact?n+1:Math.floor(q)+1],items=[];
  for(var i=0;i<2;i++){
    var count=counts[i],length=Math.round(count*step*1000000)/1000000;
    var item={side:i===0?'lower':'upper',segments:count,length:length,delta:length-required,result:null,error:'',variants:[]};
    if(count<1)item.error='Меньшей ненулевой длины по этой кратности нет.';
    else{
      var fixed=o.mode===9?['width']:['width','length'];
      for(var j=0;j<fixed.length;j++){
        var candidate=ledCopy(o);candidate.strip=length;candidate.fixedDimension=fixed[j];
        var v={fixedDimension:fixed[j],result:null,error:''};
        try{v.result=calculateLedBox(candidate);}catch(e){v.error=e.message;}
        item.variants.push(v);
      }
      var preferred=item.variants[o.fixedDimension==='length'&&o.mode!==9?1:0];
      item.result=preferred.result;item.error=preferred.error;
    }
    items.push(item);
  }
  return {enabled:true,exact:exact,step:step,segments:n,items:items,base:base,mode:o.mode,requiredStrip:required};
}
function ledCutStep(){var field=document.getElementById('LedCutStep');return field&&String(field.value).replace(/\s/g,'')!==''?ledReadNumber('LedCutStep'):0;}
function renderLedCutOptions(cuts){
  var panel=document.getElementById('ledCutOptions');if(!panel)return;
  panel.style.display=cuts&&cuts.enabled?'block':'none';if(!cuts||!cuts.enabled)return;
  var hint=document.getElementById('ledCutHint');
  hint.textContent=cuts.exact?'Этим размерам подходит лента '+ledMM(cuts.segments*cuts.step)+' мм: '+cuts.segments+' × '+ledMM(cuts.step)+' мм.':'Для этих размеров нужно около '+ledMM(cuts.requiredStrip)+' мм ленты. Ниже — ближайшие габариты под кратность '+ledMM(cuts.step)+' мм.';
  hint.style.color=cuts.exact?'#24516a':'#a34d13';
  for(var i=0;i<cuts.items.length;i++){
    var item=cuts.items[i],suffix=item.side==='lower'?'Lower':'Upper',button=document.getElementById('LedCut'+suffix),widthButton=document.getElementById('LedCut'+suffix+'Width');
    var text='Лента '+ledMM(item.length)+' мм';
    if(item.segments>0)text+=' · '+item.segments+' × '+ledMM(cuts.step)+' мм';
    var first=item.variants[0],second=item.variants[1];
    if(first&&first.result)text+='\n'+(cuts.mode===9?'Диаметр '+ledMM(first.result.width):'При ширине '+ledMM(first.result.width)+': длина '+ledMM(first.result.length))+' мм';
    else text+='\n'+(first?first.error:item.error);
    if(second)text+='\n'+(second.result?'При длине '+ledMM(second.result.length)+': ширина '+ledMM(second.result.width)+' мм':'При этой длине нет допустимой ширины.');
    document.getElementById('ledCut'+suffix+'Info').textContent=text;
    button.textContent=first&&first.result?(cuts.mode===9?'Ø '+ledMM(first.result.width):'Длина '+ledMM(first.result.length))+' мм':'Недоступно';button.disabled=!(first&&first.result);
    widthButton.style.display=cuts.mode===9?'none':'block';
    widthButton.textContent=second&&second.result?'Ширина '+ledMM(second.result.width)+' мм':'Недоступно';widthButton.disabled=!(second&&second.result);
  }
}
function chooseLedCut(side,fixedDimension){
  try{
    var cuts=calculateLedCutOptions(ledFormOptions(),ledCutStep());
    for(var i=0;i<cuts.items.length;i++)if(cuts.items[i].side===side){
      var variants=cuts.items[i].variants,choice=null;
      for(var j=0;j<variants.length;j++)if(variants[j].fixedDimension===(fixedDimension||'width'))choice=variants[j].result;
      if(!choice)return false;
      ledSetSizeValue('LedBoxWidth',choice.width.toFixed(3));
      if(cuts.mode!==9)ledSetSizeValue('LedBoxLength',choice.length.toFixed(3));
      document.getElementById('ledApplied').textContent='';updateLedCalculator();
      if(typeof queueSettingsSave==='function')queueSettingsSave();return true;
    }
  }catch(e){updateLedCalculator();}
  return false;
}
function ledSetSizeValue(id,value){var field=document.getElementById(id);if(field.value!==value)field.value=value;}
function updateLedCalculator(){
  var result=document.getElementById('ledResult'),button=document.getElementById('LedApply');if(!result||!button)return;
  button.disabled=true;var cuts=null;
  try{
    var o=ledFormOptions(),step=ledCutStep();
    var lengthRow=document.getElementById('ledDesiredLengthRow');if(lengthRow)lengthRow.style.display=step>0?'none':'';
    cuts=calculateLedCutOptions(o,step);renderLedCutOptions(cuts);
    var r=cuts.enabled?cuts.base:calculateLedBox(o),names={9:'Круглая коробка',10:'Овал — эллипс',11:'Овал — прямые боковины'};
    if(!cuts.enabled){
      if(o.mode===9||ledFixedSize==='length')ledSetSizeValue('LedBoxWidth',r.width.toFixed(3));
      if(o.mode!==9&&ledFixedSize!=='length')ledSetSizeValue('LedBoxLength',r.length.toFixed(3));
    }
    document.getElementById('ledSizeHint').textContent=cuts.enabled?'По кратности: задайте габариты свободно. Желаемая длина ленты не используется.':o.mode===9?'Диаметр определяется длиной ленты.':ledFixedSize==='length'?'Длина сохранена, ширина пересчитана под ленту.':'Ширина сохранена, длина пересчитана под ленту.';
    document.getElementById('ledSource').textContent=names[o.mode]+' · стенка '+ledMM(o.thickness)+' мм\nЛента: толщина '+ledMM(o.stripThickness)+' мм · ширина '+ledMM(o.stripWidth)+' мм\n'+(o.closed?'Закрытые пазы · перемычка '+ledMM(o.bridge)+' мм':'Краевые соединения')+'\nЛиния расчёта: '+ledMM(o.lineDepth)+' мм от приклеиваемой стороны';
    document.getElementById('ledCurrent').textContent=(r.currentPerimeter>0?'На первой вкладке: периметр '+ledMM(r.currentPerimeter)+' мм. ':'')+'Ширина ленты '+ledMM(o.stripWidth)+' мм; доступная высота '+ledMM(r.clearHeight)+' мм.';
    result.textContent=cuts.enabled?'Для введённых габаритов нужна лента ≈ '+ledMM(cuts.requiredStrip)+' мм\nПромежуток между концами: '+ledMM(o.gap)+' мм':'По месту ленты: '+ledMM(r.perimeter)+' мм\nЛента '+ledMM(o.strip)+' мм + промежуток '+ledMM(o.gap)+' мм';
    button.textContent=o.mode===9?'Применить диаметр':'Применить оба размера';button.disabled=cuts.enabled&&!cuts.exact;
    return r;
  }catch(e){if(!cuts)renderLedCutOptions(null);result.textContent=e.message;document.getElementById('ledSource').textContent='Расчёт использует текущие значения вкладки «Параметры».';document.getElementById('ledCurrent').textContent='';document.getElementById('ledSizeHint').textContent='';return null;}
}
function applyLedSize(){
  var r=updateLedCalculator();if(!r||document.getElementById('LedApply').disabled)return false;
  document.getElementById('shirina').value=r.width.toFixed(3);
  if(r.field!=='shirina')document.getElementById('dlinna').value=r.length.toFixed(3);
  document.getElementById('LedBoxWidth').value=document.getElementById('shirina').value;
  if(r.field!=='shirina')document.getElementById('LedBoxLength').value=document.getElementById('dlinna').value;
  ledSizeSource=ledSourceSignature();
  if(typeof updateDimensions==='function')updateDimensions();
  updateLedCalculator();document.getElementById('ledApplied').textContent='Размер применён на вкладке «Параметры». Для новых векторов нажмите «Создать в Aspire».';
  if(typeof queueSettingsSave==='function')queueSettingsSave();return true;
}
if(typeof document!=='undefined'&&document.addEventListener){
  document.addEventListener('DOMContentLoaded',updateLedCalculator,false);
  document.addEventListener('input',function(event){var id=event&&event.target?event.target.id:'';if(id==='LedBoxWidth')ledFixedSize='width';if(id==='LedBoxLength')ledFixedSize='length';var applied=document.getElementById('ledApplied');if(applied)applied.textContent='';updateLedCalculator();},false);
  document.addEventListener('change',updateLedCalculator,false);
  window.setInterval(function(){var page=document.getElementById('led');if(page&&(' '+page.className+' ').indexOf(' shown ')>=0)updateLedCalculator();},750);
}
