/* ES5, native Aspire HTML dialog. Distances are millimetres. */
var ledFixedSize='width',ledSizeSource=null;
var ledCutStart=1,ledCutPageKey=null,ledSelectedCut=null,ledCutRenderKey=null,ledCutCache=null;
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
function ledGeometrySettings(o){
  if(o.mode!==9&&o.mode!==10&&o.mode!==11)throw new Error('Выберите на вкладке «Параметры» круглую коробку или один из двух овалов.');
  function positive(x,name){if(!isFinite(x)||x<=0)throw new Error('Укажите '+name+' больше нуля.');}
  function nonnegative(x,name){if(!isFinite(x)||x<0)throw new Error('Укажите '+name+' не меньше нуля.');}
  positive(o.thickness,'толщину материала');positive(o.cutter,'диаметр фрезы');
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
  var inset=edge+o.thickness+o.offset+o.lineDepth;
  return {edge:edge,inset:inset,clearHeight:clearHeight};
}
function ledValidateShape(o,width,length,settings){
  var edge=settings.edge;
  if(width>10000||length>10000)throw new Error('Размер коробки превышает 10000 мм.');
  var small=Math.min(width,length)/2,large=Math.max(width,length)/2;
  var outerRadius=o.mode===10?small*small/large:small;
  var innerRadius=outerRadius-edge-o.thickness;
  if(innerRadius<=2*Math.max(o.thickness,o.cutter))throw new Error('Для этой длины ленты и ширины радиус слишком мал под материал и фрезу. Измените ширину или длину ленты.');
  if(innerRadius<=o.offset+o.stripThickness)throw new Error('Толщина ленты и подложки больше доступного внутреннего радиуса.');
}
function calculateLedBox(o){
  var settings=ledGeometrySettings(o),edge=settings.edge,inset=settings.inset,clearHeight=settings.clearHeight;
  if(!isFinite(o.strip)||o.strip<=0)throw new Error('Укажите длину ленты больше нуля.');
  var fixed=o.mode!==9&&o.fixedDimension==='length'?o.currentLength:o.width;
  if(!isFinite(fixed)||fixed<=0)throw new Error('Укажите положительный габарит коробки.');
  var target=o.strip+o.gap;
  var width=o.width,length=o.currentLength;
  if(o.mode===9){width=target/Math.PI+2*inset;length=width;}
  else{
    var low=.001,high=10000,solveWidth=o.fixedDimension==='length';
    function perimeter(value){return ledOuterPerimeter(o.mode,solveWidth?value:width,solveWidth?length:value)-2*Math.PI*inset;}
    if(target<=perimeter(low)||target>perimeter(high))throw new Error('При этом размере длина ленты не даёт второй размер в пределах 10000 мм. Измените размер коробки или длину ленты.');
    for(var i=0;i<60;i++){var mid=(low+high)/2;if(perimeter(mid)<target)low=mid;else high=mid;}
    if(solveWidth)width=(low+high)/2;else length=(low+high)/2;
  }
  ledValidateShape(o,width,length,settings);
  var sourceWidth=o.sourceWidth===undefined?o.width:o.sourceWidth;
  var current=o.mode===9?sourceWidth:o.sourceLength===undefined?o.currentLength:o.sourceLength;
  var currentP=isFinite(sourceWidth)&&sourceWidth>0&&isFinite(current)&&current>0?ledOuterPerimeter(o.mode,sourceWidth,current)-2*Math.PI*inset:null;
  return {width:width,length:length,perimeter:ledOuterPerimeter(o.mode,width,length)-2*Math.PI*inset,
    target:target,currentPerimeter:currentP,wallInset:edge,innerInset:inset,clearHeight:clearHeight,field:o.mode===9?'shirina':'dlinna'};
}
function ledReadNumber(id){
  var el=document.getElementById(id),s=el?String(el.value).replace(/^\s+|\s+$/g,'') : '';
  return /^[+-]?(?:[0-9]+(?:[.,][0-9]*)?|[.,][0-9]+)(?:[eE][+-]?[0-9]+)?$/.test(s)?Number(s.replace(',','.')):NaN;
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
function calculateLedCutOptions(o,step,start,pageSize){
  if(!isFinite(step)||step<0)throw new Error('Кратность реза должна быть не меньше нуля; 0 — не учитывать.');
  if(step===0)return {enabled:false,items:[]};
  var settings=ledGeometrySettings(o),maxStrip=Math.PI*10000-2*Math.PI*settings.inset-o.gap;
  var total=Math.max(0,Math.floor(maxStrip/step));
  if(!isFinite(total)||total>9007199254740991)throw new Error('Кратность слишком мала для расчёта.');
  pageSize=Math.max(1,Math.min(20,Math.floor(pageSize||10)));
  var lastStart=total?Math.floor((total-1)/pageSize)*pageSize+1:1;
  start=Math.max(1,Math.min(lastStart,Math.floor(start||1)));start=Math.floor((start-1)/pageSize)*pageSize+1;
  var end=Math.min(total,start+pageSize-1),items=[],ratios=o.mode===9?[1]:[1,1.25,1.5,2,2.5,3,4,5];
  for(var n=start;n<=end;n++){
    var length=Math.round(n*step*1000000)/1000000,item={segments:n,length:length,pairs:[],error:''};
    for(var j=0;j<ratios.length;j++){
      var ratio=ratios[j],unit=ledOuterPerimeter(o.mode,1,ratio);
      var width=(length+o.gap+2*Math.PI*settings.inset)/unit,boxLength=width*ratio;
      try{
        ledValidateShape(o,width,boxLength,settings);
        item.pairs.push({ratio:ratio,width:width,length:boxLength,perimeter:ledOuterPerimeter(o.mode,width,boxLength)-2*Math.PI*settings.inset,
          target:length+o.gap,strip:length,clearHeight:settings.clearHeight,field:o.mode===9?'shirina':'dlinna'});
      }catch(e){item.error=e.message;}
    }
    items.push(item);
  }
  return {enabled:true,step:step,mode:o.mode,start:start,end:end,total:total,pageSize:pageSize,items:items};
}
function ledCutStep(){var field=document.getElementById('LedCutStep');return field&&String(field.value).replace(/\s/g,'')!==''?ledReadNumber('LedCutStep'):0;}
function ledCutKey(o,step){return JSON.stringify([o.mode,step,o.thickness,o.cutter,o.closed,o.bridge,o.allowance,o.gap,o.offset,o.stripThickness,o.lineDepth,o.stripWidth,o.height,o.panelThickness]);}
function ledCutPage(o,step){
  var key=ledCutKey(o,step);if(key!==ledCutPageKey){ledCutStart=1;ledCutPageKey=key;ledSelectedCut=null;}
  var cacheKey=key+'|'+ledCutStart;
  if(!ledCutCache||ledCutCache.key!==cacheKey)ledCutCache={key:cacheKey,value:calculateLedCutOptions(o,step,ledCutStart)};
  var cuts=ledCutCache.value;ledCutStart=cuts.start||1;cuts.key=key;return cuts;
}
function ledEscape(s){return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');}
function renderLedCutOptions(cuts){
  var panel=document.getElementById('ledCutOptions');if(!panel)return;
  panel.style.display=cuts&&cuts.enabled?'block':'none';if(!cuts||!cuts.enabled){ledCutRenderKey=null;return;}
  var selected=ledSelectedCut&&ledSelectedCut.key===cuts.key?ledSelectedCut:null;
  var renderKey=cuts.key+'|'+cuts.start+'|'+(selected?selected.segments+'|'+selected.pair.ratio:'');
  if(renderKey===ledCutRenderKey)return;ledCutRenderKey=renderKey;
  document.getElementById('ledCutHint').textContent='Все кратные длины ленты: '+ledMM(cuts.step)+', '+ledMM(2*cuts.step)+', '+ledMM(3*cuts.step)+' мм и далее. Для каждой — несколько пар габаритов с разными пропорциями.';
  var html='<thead><tr><th>Лента, мм</th><th>'+(cuts.mode===9?'Диаметр коробки, мм':'Доступные размеры: длина × ширина, мм')+'</th></tr></thead><tbody>';
  for(var i=0;i<cuts.items.length;i++){
    var row=cuts.items[i];html+='<tr><td><strong>'+ledMM(row.length)+'</strong><br><span class="note">'+row.segments+' × '+ledMM(cuts.step)+'</span></td><td>';
    if(!row.pairs.length)html+='<span class="note" title="'+ledEscape(row.error)+'">Нет допустимых габаритов</span>';
    for(var j=0;j<row.pairs.length;j++){
      var pair=row.pairs[j],chosen=selected&&selected.segments===row.segments&&selected.pair.ratio===pair.ratio;
      html+='<button type="button" id="LedPair_'+row.segments+'_'+j+'" class="secondary led-pair'+(chosen?' led-chosen':'')+'" onclick="chooseLedCutPair('+row.segments+','+j+')">'+(cuts.mode===9?'Ø '+ledMM(pair.width):ledMM(pair.length)+' × '+ledMM(pair.width))+'</button>';
    }
    html+='</td></tr>';
  }
  html+='</tbody>';document.getElementById('ledCutTable').innerHTML=html;
  document.getElementById('ledCutRange').textContent=cuts.total?'Длины '+cuts.start+'–'+cuts.end+' из '+cuts.total+' · максимальный габарит 10000 мм':'Для этой кратности нет габаритов до 10000 мм.';
  document.getElementById('LedCutPrev').disabled=cuts.start<=1;
  document.getElementById('LedCutNext').disabled=cuts.end>=cuts.total;
}
function moveLedCutPage(direction){
  try{var o=ledFormOptions(),step=ledCutStep(),cuts=ledCutPage(o,step);if(!cuts.enabled)return false;
    if(direction<0&&cuts.start<=1||direction>0&&cuts.end>=cuts.total)return false;
    ledCutStart=Math.max(1,cuts.start+direction*cuts.pageSize);updateLedCalculator();return true;
  }catch(e){updateLedCalculator();return false;}
}
function chooseLedCutPair(segments,pairIndex){
  try{
    var o=ledFormOptions(),step=ledCutStep(),cuts=calculateLedCutOptions(o,step,segments,1);
    if(!cuts.enabled||!cuts.items.length||cuts.items[0].segments!==segments)return false;
    var row=cuts.items[0],pair=row.pairs[pairIndex];if(!pair)return false;
    ledCutPageKey=ledCutKey(o,step);ledSelectedCut={key:ledCutPageKey,segments:segments,pair:pair};
    ledSetSizeValue('LedBoxWidth',pair.width.toFixed(3));ledSetSizeValue('LedBoxLength',pair.length.toFixed(3));
    document.getElementById('ledApplied').textContent='';updateLedCalculator();
    if(typeof queueSettingsSave==='function')queueSettingsSave();return true;
  }catch(e){updateLedCalculator();return false;}
}
function ledSetSizeValue(id,value){var field=document.getElementById(id);if(field.value!==value)field.value=value;}
function updateLedCalculator(){
  var result=document.getElementById('ledResult'),button=document.getElementById('LedApply');if(!result||!button)return;
  button.disabled=true;var footerButton=document.getElementById('LedApplyTable');if(footerButton)footerButton.disabled=true;var cuts=null;
  try{
    var o=ledFormOptions(),step=ledCutStep();
    var lengthRow=document.getElementById('ledDesiredLengthRow');if(lengthRow)lengthRow.style.display=step>0?'none':'';
    cuts=ledCutPage(o,step);renderLedCutOptions(cuts);
    document.getElementById('ledBoxSizeTable').style.display=cuts.enabled?'none':'';
    document.getElementById('ledSizeLegend').textContent=cuts.enabled?'Подбор по кратности реза':'Связанные размеры коробки';
    if(cuts.enabled){
      var selected=ledSelectedCut&&ledSelectedCut.key===cuts.key?ledSelectedCut:null;
      document.getElementById('ledSizeHint').textContent='Выберите готовую пару длина × ширина в таблице ниже. Текущие габариты не фиксируются.';
      document.getElementById('ledSource').textContent='Материал: '+ledMM(o.thickness)+' мм · лента: '+ledMM(o.stripThickness)+' × '+ledMM(o.stripWidth)+' мм';
      document.getElementById('ledCurrent').textContent='При расчёте учитываются материал, оболочка ленты, подложка и параметры пазов.';
      result.textContent=selected?'Выбрано: '+ledMM(selected.pair.length)+' × '+ledMM(selected.pair.width)+' мм\nЛента '+ledMM(selected.pair.strip)+' мм = '+selected.segments+' × '+ledMM(step)+' мм':'Таблица по кратности '+ledMM(step)+' мм.\nНажмите на подходящие габариты.';
      button.textContent='Применить выбранные габариты';button.disabled=!selected;
      if(footerButton)footerButton.disabled=!selected;
      document.getElementById('ledSelectedTable').textContent=selected?'Выбрано: '+ledMM(selected.pair.length)+' × '+ledMM(selected.pair.width)+' мм · лента '+ledMM(selected.pair.strip)+' мм':'Выберите пару габаритов в таблице.';
      return selected?selected.pair:null;
    }
    var r=calculateLedBox(o),names={9:'Круглая коробка',10:'Овал — эллипс',11:'Овал — прямые боковины'};
    if(!cuts.enabled){
      if(o.mode===9||ledFixedSize==='length')ledSetSizeValue('LedBoxWidth',r.width.toFixed(3));
      if(o.mode!==9&&ledFixedSize!=='length')ledSetSizeValue('LedBoxLength',r.length.toFixed(3));
    }
    document.getElementById('ledSizeHint').textContent=cuts.enabled?'По кратности: задайте габариты свободно. Желаемая длина ленты не используется.':o.mode===9?'Диаметр определяется длиной ленты.':ledFixedSize==='length'?'Длина сохранена, ширина пересчитана под ленту.':'Ширина сохранена, длина пересчитана под ленту.';
    document.getElementById('ledSource').textContent=names[o.mode]+' · стенка '+ledMM(o.thickness)+' мм\nЛента: толщина '+ledMM(o.stripThickness)+' мм · ширина '+ledMM(o.stripWidth)+' мм\n'+(o.closed?'Закрытые пазы · перемычка '+ledMM(o.bridge)+' мм':'Краевые соединения')+'\nЛиния расчёта: '+ledMM(o.lineDepth)+' мм от приклеиваемой стороны';
    document.getElementById('ledCurrent').textContent=(r.currentPerimeter>0?'На первой вкладке: периметр '+ledMM(r.currentPerimeter)+' мм. ':'')+'Ширина ленты '+ledMM(o.stripWidth)+' мм; доступная высота '+ledMM(r.clearHeight)+' мм.';
    result.textContent=cuts.enabled?'Для введённых габаритов нужна лента ≈ '+ledMM(cuts.requiredStrip)+' мм\nПромежуток между концами: '+ledMM(o.gap)+' мм':'По месту ленты: '+ledMM(r.perimeter)+' мм\nЛента '+ledMM(o.strip)+' мм + промежуток '+ledMM(o.gap)+' мм';
    button.textContent=o.mode===9?'Применить диаметр':'Применить оба размера';button.disabled=false;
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
