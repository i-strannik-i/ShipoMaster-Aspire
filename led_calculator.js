/* ES5, native Aspire HTML dialog. Distances are millimetres. */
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
  positive(o.width,'ширину / диаметр');positive(o.thickness,'толщину материала');positive(o.cutter,'диаметр фрезы');positive(o.strip,'длину ленты');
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
    var low=.001,high=10000;
    function perimeter(l){return ledOuterPerimeter(o.mode,width,l)-2*Math.PI*inset;}
    if(target<=perimeter(low)||target>perimeter(high))throw new Error('При этой ширине длина ленты не даёт размер в пределах 10000 мм. Измените ширину или длину ленты.');
    for(var i=0;i<60;i++){var mid=(low+high)/2;if(perimeter(mid)<target)low=mid;else high=mid;}
    length=(low+high)/2;
  }
  if(width>10000||length>10000)throw new Error('Размер коробки превышает 10000 мм.');
  var small=Math.min(width,length)/2,large=Math.max(width,length)/2;
  var outerRadius=o.mode===10?small*small/large:small;
  var innerRadius=outerRadius-edge-o.thickness;
  if(innerRadius<=2*Math.max(o.thickness,o.cutter))throw new Error('Для этой длины ленты и ширины радиус слишком мал под материал и фрезу. Измените ширину или длину ленты.');
  if(innerRadius<=o.offset+o.stripThickness)throw new Error('Толщина ленты и подложки больше доступного внутреннего радиуса.');
  var current=o.mode===9?o.width:o.currentLength;
  var currentP=isFinite(current)&&current>0?ledOuterPerimeter(o.mode,o.width,current)-2*Math.PI*inset:null;
  return {width:width,length:length,perimeter:ledOuterPerimeter(o.mode,width,length)-2*Math.PI*inset,
    target:target,currentPerimeter:currentP,wallInset:edge,innerInset:inset,clearHeight:clearHeight,field:o.mode===9?'shirina':'dlinna'};
}
function ledReadNumber(id){
  var el=document.getElementById(id),s=el?String(el.value).replace(/\s/g,'').replace(',','.') : '';
  return s===''?NaN:Number(s);
}
function ledFormOptions(){
  var select=document.getElementById('mode'),index=select.selectedIndex;
  if(!(index>=0))index=parseInt(select.value,10);
  var stripThickness=ledReadNumber('LedThickness'),auto=document.getElementById('LedMidline').checked;
  var depth=document.getElementById('LedLine');depth.readOnly=auto;
  var row=document.getElementById('ledLineRow');if(row)row.style.display=auto?'none':'';
  if(auto)depth.value=isFinite(stripThickness)?String(stripThickness/2):'';
  return {mode:index,width:ledReadNumber('shirina'),currentLength:ledReadNumber('dlinna'),
    thickness:ledReadNumber('dMaterial'),cutter:ledReadNumber('dFreza'),closed:document.getElementById('bottom_in_grooves').checked,
    bridge:ledReadNumber('SmeshenieDno'),allowance:ledReadNumber('Zazor'),strip:ledReadNumber('LedLength'),
    gap:ledReadNumber('LedGap'),offset:ledReadNumber('LedOffset'),stripThickness:stripThickness,lineDepth:ledReadNumber('LedLine'),
    stripWidth:ledReadNumber('LedWidth'),height:ledReadNumber('visota'),panelThickness:document.getElementById('bottom_same').checked?ledReadNumber('dMaterial'):ledReadNumber('DMaterialDna')};
}
function ledMM(n){return n.toFixed(3).replace(/0+$/,'').replace(/\.$/,'').replace('.',',');}
function updateLedCalculator(){
  var result=document.getElementById('ledResult'),button=document.getElementById('LedApply');if(!result||!button)return;
  button.disabled=true;
  try{
    var o=ledFormOptions(),r=calculateLedBox(o),names={9:'Круглая коробка',10:'Овал — эллипс',11:'Овал — прямые боковины'};
    document.getElementById('ledSource').textContent=names[o.mode]+'\n'+(o.mode===9?'Текущий диаметр: ':'Ширина: ')+ledMM(o.width)+' мм · стенка '+ledMM(o.thickness)+' мм\nЛента: толщина '+ledMM(o.stripThickness)+' мм · ширина '+ledMM(o.stripWidth)+' мм\n'+(o.closed?'Закрытые пазы · перемычка '+ledMM(o.bridge)+' мм':'Краевые соединения')+'\nЛиния расчёта: '+ledMM(o.lineDepth)+' мм от приклеиваемой стороны';
    document.getElementById('ledCurrent').textContent=(r.currentPerimeter>0?'Сейчас по месту ленты: '+ledMM(r.currentPerimeter)+' мм. ':'')+'Ширина ленты '+ledMM(o.stripWidth)+' мм; доступная высота '+ledMM(r.clearHeight)+' мм.';
    result.textContent=(o.mode===9?'Новый наружный диаметр: '+ledMM(r.width):'Новая наружная длина: '+ledMM(r.length))+' мм\n'+(o.mode===9?'':'Ширина остаётся '+ledMM(r.width)+' мм\n')+'По месту ленты: '+ledMM(r.perimeter)+' мм\nЛента '+ledMM(o.strip)+' мм + промежуток '+ledMM(o.gap)+' мм';
    button.textContent=o.mode===9?'Применить диаметр':'Применить длину';button.disabled=false;
    return r;
  }catch(e){result.textContent=e.message;document.getElementById('ledSource').textContent='Расчёт использует текущие значения вкладки «Параметры».';document.getElementById('ledCurrent').textContent='';return null;}
}
function applyLedSize(){
  var r=updateLedCalculator();if(!r)return false;
  var field=document.getElementById(r.field);field.value=(r.field==='shirina'?r.width:r.length).toFixed(3);
  if(typeof updateDimensions==='function')updateDimensions();
  updateLedCalculator();document.getElementById('ledApplied').textContent='Размер применён на вкладке «Параметры». Для новых векторов нажмите «Создать в Aspire».';
  if(typeof queueSettingsSave==='function')queueSettingsSave();return true;
}
if(typeof document!=='undefined'&&document.addEventListener){
  document.addEventListener('DOMContentLoaded',updateLedCalculator,false);
  document.addEventListener('input',function(){var applied=document.getElementById('ledApplied');if(applied)applied.textContent='';updateLedCalculator();},false);
  document.addEventListener('change',updateLedCalculator,false);
  window.setInterval(function(){var page=document.getElementById('led');if(page&&(' '+page.className+' ').indexOf(' shown ')>=0)updateLedCalculator();},750);
}
