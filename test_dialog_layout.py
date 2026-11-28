"""Browser regression for Aspire's stale clientHeight and a focused input."""
import html,json,re,subprocess,tempfile,unittest
from pathlib import Path
from geometry_worker import DEFAULTS

ROOT=Path(__file__).resolve().parent
EDGE=Path(r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe')

@unittest.skipUnless(EDGE.exists(),'Microsoft Edge is needed for layout rendering')
class DialogLayoutTests(unittest.TestCase):
    def test_kerf_check_and_hint_are_visible_on_parameters(self):
        source=(ROOT/'ShipoMaster_Aspire.html').read_text(encoding='utf-8').replace('<head>','<head><base href="'+ROOT.as_uri()+'/">',1)
        config=DEFAULTS|dict(mode=9,shirina=300,dlinna=300,visota=200,dMaterial=4,DMaterialDna=4,dFreza=4,
            Zazor=.05,SmeshenieDno=5,bottom_in_grooves=True,roof_cut_type=2,auto_joints=True,
            KerfToolDiameter=8,kerf_tool_type=1,KerfRemaining=1,kerf_auto_remaining=False,kerf_same_tool=False)
        fixture='''<script>
var values=%s;
document.getElementById('mode').add(new Option('Круглая коробка','9'));
document.getElementById('count_mode').add(new Option('По количеству пазов','1'));
for(var key in values){var field=document.getElementById(key);if(field){if(typeof values[key]==='boolean')field.checked=values[key];else field.value=values[key];}}
document.getElementById('KerfToolName').textContent='Ball Nose (8 mm)';
document.addEventListener('DOMContentLoaded',function(){
 var count=0;document.getElementById('CheckKerfTool').onclick=function(){count++;document.getElementById('kerf_tool_hint').textContent='Проверенные пары:\\nКонтуры End Mill Ø3 + пропилы Ball Nose Ø6 мм.';};document.getElementById('CheckKerfTool').click();
 var diameter=document.getElementById('KerfToolDiameter'),button=document.getElementById('CheckKerfTool'),hint=document.getElementById('kerf_tool_hint'),r={hidden:diameter.getBoundingClientRect().width===0,readonly:diameter.readOnly,name:document.getElementById('KerfToolName').textContent,hint:hint.textContent,calls:count,onParameters:document.getElementById('parameters').contains(button),buttonVisible:button.getBoundingClientRect().width>0,hintVisible:hint.getBoundingClientRect().width>0};
 var report=document.createElement('pre');report.id='kerfToolMetrics';report.style.display='none';report.textContent=JSON.stringify(r);document.body.appendChild(report);
});
</script>'''%json.dumps(config,ensure_ascii=False)
        out=ROOT/'output/Kerf_Tool_Hints';out.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp);page=folder/'tools.html';page.write_text(source.replace('</body>',fixture+'</body>'),encoding='utf-8')
            result=subprocess.run([str(EDGE),'--headless','--disable-gpu','--no-first-run','--disable-background-networking',
                '--user-data-dir='+str(folder/'profile'),'--window-size=1000,1050','--virtual-time-budget=1200',
                '--screenshot='+str(out/'tools.png'),'--dump-dom',page.as_uri()],capture_output=True,text=True,encoding='utf-8',check=True,timeout=40)
            match=re.search(r'<pre id="kerfToolMetrics"[^>]*>(.*?)</pre>',result.stdout,re.S)
            self.assertIsNotNone(match,result.stderr[-1000:]);m=json.loads(html.unescape(match[1]))
            self.assertTrue(m['hidden']);self.assertTrue(m['readonly']);self.assertEqual(m['calls'],1)
            self.assertIn('8 mm',m['name']);self.assertIn('Ball Nose Ø6',m['hint'])
            self.assertTrue(m['onParameters']);self.assertTrue(m['buttonVisible']);self.assertTrue(m['hintVisible'])

    def test_owned_notice_is_above_controls_and_blocks_background_actions(self):
        source=(ROOT/'ShipoMaster_Aspire.html').read_text(encoding='utf-8').replace('<head>','<head><base href="'+ROOT.as_uri()+'/">',1)
        fixture='''<script>
document.addEventListener('DOMContentLoaded',function(){
 var runs=0;document.getElementById('MouseRun').onclick=function(){runs++;};
 document.getElementById('dialog_notice').textContent='Фреза не подходит.\\nНабор Poly: End Mill 2 / 3 / 4 мм.';
 document.getElementById('dialog_notice_sequence').value='1';syncGadgetNotice();
 armMouseAction({which:1},'Create');runMouseAction({},'Create');
 var escaped=new KeyboardEvent('keydown',{key:'Escape',keyCode:27,bubbles:true,cancelable:true});document.dispatchEvent(escaped);
 var ok=document.getElementById('GadgetNoticeOK'),box=document.getElementById('gadgetNotice'),r=ok.getBoundingClientRect();
 var m={visible:box.style.display,topmost:document.elementFromPoint(r.left+r.width/2,r.top+r.height/2)===ok,runs:runs,callbacks:updateCallbackSafe(),focus:document.activeElement.id,escaped:escaped.defaultPrevented,text:document.getElementById('gadgetNoticeText').textContent};
 var report=document.createElement('pre');report.id='noticeMetrics';report.style.display='none';report.textContent=JSON.stringify(m);document.body.appendChild(report);
});
</script>'''
        out=ROOT/'output/Owned_Notice';out.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp);page=folder/'notice.html';page.write_text(source.replace('</body>',fixture+'</body>'),encoding='utf-8')
            result=subprocess.run([str(EDGE),'--headless','--disable-gpu','--no-first-run','--disable-background-networking',
                '--user-data-dir='+str(folder/'profile'),'--window-size=1000,900','--virtual-time-budget=1000',
                '--screenshot='+str(out/'notice.png'),'--dump-dom',page.as_uri()],capture_output=True,text=True,encoding='utf-8',check=True,timeout=40)
            match=re.search(r'<pre id="noticeMetrics"[^>]*>(.*?)</pre>',result.stdout,re.S)
            self.assertIsNotNone(match,result.stderr[-1000:]);m=json.loads(html.unescape(match[1]))
            self.assertEqual(m['visible'],'block');self.assertTrue(m['topmost']);self.assertEqual(m['runs'],0)
            self.assertFalse(m['callbacks']);self.assertEqual(m['focus'],'GadgetNoticeOK');self.assertTrue(m['escaped'])
            self.assertIn('Набор Poly',m['text'])

    def test_delayed_background_offer_is_visible_without_opening_about(self):
        source=(ROOT/'ShipoMaster_Aspire.html').read_text(encoding='utf-8')
        source=source.replace('<head>','<head><base href="'+ROOT.as_uri()+'/">',1)
        fixture='''<script>
document.hasFocus=function(){return true;};
var updateStarts=0,updatePolls=0,pollsWhileTyping=0,earlyStarts=-1,readyForUpdate=false,firstStart=0,fixtureStart=performance.now();
document.getElementById('mode').add(new Option('Простой','0'));
document.getElementById('CheckUpdate').addEventListener('click',function(){updateStarts++;firstStart=performance.now()-fixtureStart;document.getElementById('update_check_state').value='pending';});
document.getElementById('PollUpdateCheck').addEventListener('click',function(){
 updatePolls++;if(document.activeElement.id==='shirina')pollsWhileTyping++;
 if(readyForUpdate){document.getElementById('update_check_state').value='done';document.getElementById('update_available').value='1';document.getElementById('about_update_status').textContent='Доступна версия 99.0.0. Нажмите «Обновить».';}
});
window.setTimeout(function(){earlyStarts=updateStarts;},2900);
window.setTimeout(function(){var input=document.getElementById('shirina');input.value='300';input.focus();},3400);
window.setTimeout(function(){document.getElementById('shirina').blur();readyForUpdate=true;},5500);
window.setTimeout(function(){
 var r={starts:updateStarts,polls:updatePolls,early:earlyStarts,first:firstStart,whileTyping:pollsWhileTyping,value:document.getElementById('shirina').value,visible:document.getElementById('startupUpdateNotice').style.display,message:document.getElementById('startupUpdateMessage').textContent,aboutOpen:document.getElementById('about').className.indexOf('shown')>=0};
 var report=document.createElement('pre');report.id='asyncMetrics';report.style.display='none';report.textContent=JSON.stringify(r);document.body.appendChild(report);
},6800);
</script>'''
        out=ROOT/'output/Async_Update';out.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp);page=folder/'startup.html';page.write_text(source.replace('</body>',fixture+'</body>'),encoding='utf-8')
            result=subprocess.run([str(EDGE),'--headless','--disable-gpu','--no-first-run','--disable-background-networking',
                '--user-data-dir='+str(folder/'profile'),'--window-size=1000,900','--virtual-time-budget=7200',
                '--screenshot='+str(out/'startup_offer.png'),'--dump-dom',page.as_uri()],capture_output=True,text=True,encoding='utf-8',check=True,timeout=40)
            match=re.search(r'<pre id="asyncMetrics"[^>]*>(.*?)</pre>',result.stdout,re.S)
            self.assertIsNotNone(match,result.stderr[-1000:]);m=json.loads(html.unescape(match[1]))
            self.assertEqual(m['starts'],1);self.assertEqual(m['early'],0);self.assertGreaterEqual(m['first'],3000)
            self.assertGreater(m['polls'],0);self.assertEqual(m['whileTyping'],0);self.assertEqual(m['value'],'300')
            self.assertEqual(m['visible'],'block');self.assertIn('99.0.0',m['message']);self.assertFalse(m['aboutOpen'])

    def test_pages_fill_resized_window_with_stale_viewport_and_focused_input(self):
        source=(ROOT/'ShipoMaster_Aspire.html').read_text(encoding='utf-8')
        source=source.replace('<head>','<head><base href="'+ROOT.as_uri()+'/">',1)
        config=DEFAULTS|dict(mode=11,shirina=200,dlinna=400,visota=40,dMaterial=3,DMaterialDna=3,
            dFreza=3,Zazor=.05,SmeshenieDno=5,bottom_in_grooves=True,roof_cut_type=2,
            LedLength=1000,LedGap=0,LedOffset=0,LedThickness=6,LedWidth=13,LedLine=3,LedMidline=True)
        fixture='''<script>
var fixture=%s;
var names=['Простой','Простой с перегородками','С дном в пазы','С дном в пазы с перегородками','Шип-паз под крышку','Книжка с прорезями','Прямоугольник с прорезями','Дно и крышка в пазы','Изогнутая крышка','Круглая коробка','Овальная — эллипс','Овальная — прямые боковины'];
var lists={mode:names,count_mode:['По длине паза','По количеству пазов'],roof_mount:['С отступом в закрытые пазы торцов','Накладная с фиксаторами']};
for(var k in lists){var sel=document.getElementById(k);for(var i=0;i<lists[k].length;i++){var opt=document.createElement('option');opt.text=lists[k][i];opt.value=String(i);sel.add(opt);}}
for(var key in fixture){var el=document.getElementById(key);if(el){if(typeof fixture[key]==='boolean')el.checked=fixture[key];else el.value=fixture[key];}}
document.getElementById('SaveSettings').click=function(){};
Object.defineProperty(document.documentElement,'clientHeight',{get:function(){return 790;}});
document.addEventListener('DOMContentLoaded',function(){
 var automatic=document.getElementById('auto_joints'),jointIds=['count_mode','DlinaShipa','KolPoVisote','KolPoDlinne','KolPoShirine'];
 automatic.checked=false;automatic.click();
 var autoLocked=jointIds.every(function(id){return document.getElementById(id).disabled;});
 document.getElementById('KolPoVisote').value='11';automatic.click();
 var manualUnlocked=jointIds.every(function(id){return !document.getElementById(id).disabled;})&&document.getElementById('KolPoVisote').value==='11';
 updateDimensions();var buttons=document.getElementsByTagName('button');
 for(var i=0;i<buttons.length;i++)if(buttons[i].textContent==='Калькулятор ленты')tab('led',buttons[i]);
 var bw=document.getElementById('LedBoxWidth'),bl=document.getElementById('LedBoxLength');
 bw.value='240';bw.focus();bw.dispatchEvent(new Event('input',{bubbles:true}));
 var widthHeld=bw.value==='240'&&document.activeElement===bw;
 bl.value='425.268';bl.focus();bl.dispatchEvent(new Event('input',{bubbles:true}));
 var lengthHeld=bl.value==='425.268'&&document.activeElement===bl&&Math.abs(Number(bw.value)-200)<.001;
 var unapplied=document.getElementById('dlinna').value==='400'&&document.getElementById('shirina').value==='200';
 bl.select();var selectionBefore=bl.selectionEnd-bl.selectionStart;updateLedCalculator();
 var selectionHeld=bl.selectionEnd-bl.selectionStart===selectionBefore;
 document.getElementById('LedApply').click();
 var applied=Math.abs(Number(document.getElementById('dlinna').value)-425.268)<.001;
 document.getElementById('dlinna').value='400';document.getElementById('dlinna').dispatchEvent(new Event('input',{bubbles:true}));
 document.getElementById('LedCutStep').value='500';document.getElementById('LedLength').value='987';
 document.getElementById('LedLength').dispatchEvent(new Event('input',{bubbles:true}));
 var cutBlocked=document.getElementById('LedApply').disabled;
 document.getElementById('LedPair_2_3').click();
 var cutChosen=document.getElementById('LedLength').value==='987'&&!document.getElementById('LedApply').disabled&&document.getElementById('dlinna').value==='400';
 document.getElementById('LedPair_3_1').click();
 var secondPairChosen=Number(document.getElementById('LedBoxLength').value)!==400&&Number(document.getElementById('LedBoxWidth').value)!==200;
 document.getElementById('LedCutNext').click();var nextShown=!!document.getElementById('LedPair_12_0');
 document.getElementById('LedCutPrev').click();var paginationWorks=nextShown&&!!document.getElementById('LedPair_2_0');
 document.getElementById('LedApplyTable').click();
 var pairApplied=document.getElementById('dlinna').value===document.getElementById('LedBoxLength').value&&document.getElementById('shirina').value===document.getElementById('LedBoxWidth').value;
 var input=document.getElementById('LedCutStep');input.focus();
 var nativeCreates=0,mouseRun=document.getElementById('MouseRun');
 mouseRun.onclick=function(){if(document.getElementById('MouseActionTicket').value==='Create')nativeCreates++;document.getElementById('MouseActionTicket').value='';return false;};
 var enterCancelled=true;
 ['keydown','keypress','keyup'].forEach(function(type){var e=new KeyboardEvent(type,{key:'Enter',code:'NumpadEnter',keyCode:13,which:13,bubbles:true,cancelable:true});input.dispatchEvent(e);enterCancelled=enterCancelled&&e.defaultPrevented;});
 var createButton=document.getElementById('Create');createButton.click();var keyboardDidNotCreate=nativeCreates===0&&input.value==='500';
 createButton.dispatchEvent(new MouseEvent('mousedown',{bubbles:true,button:0,buttons:1}));
 createButton.dispatchEvent(new MouseEvent('mouseup',{bubbles:true,button:0}));createButton.click();createButton.click();
 var oneMouseCreated=nativeCreates===1;input.focus();
 window.dispatchEvent(new Event('resize'));
 var page=document.getElementById('led'),dock=document.getElementById('bottomDock');
 var result={pageBottom:page.getBoundingClientRect().bottom,dockTop:dock.getBoundingClientRect().top,
   pageHeight:page.clientHeight,scrollHeight:page.scrollHeight,viewport:window.innerHeight,
   reportedHeight:document.documentElement.clientHeight,focused:document.activeElement===input,value:input.value,
   autoLocked:autoLocked,manualUnlocked:manualUnlocked,widthHeld:widthHeld,lengthHeld:lengthHeld,unapplied:unapplied,applied:applied,selectionHeld:selectionHeld,cutBlocked:cutBlocked,cutChosen:cutChosen,secondPairChosen:secondPairChosen,paginationWorks:paginationWorks,pairApplied:pairApplied,enterCancelled:enterCancelled,keyboardDidNotCreate:keyboardDidNotCreate,oneMouseCreated:oneMouseCreated,
   result:document.getElementById('ledResult').textContent,width:document.getElementById('LedBoxWidth').value,length:document.getElementById('LedBoxLength').value};
 var report=document.createElement('pre');report.id='layoutMetrics';report.style.display='none';report.textContent=JSON.stringify(result);document.body.appendChild(report);
},false);
</script>'''%json.dumps(config,ensure_ascii=False)
        out=ROOT/'output/Dialog_Layout_1.12.1';out.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp);file=folder/'layout.html';file.write_text(source.replace('</body>',fixture+'</body>'),encoding='utf-8')
            for width,height in ((900,790),(900,1650),(1300,900)):
                with self.subTest(width=width,height=height):
                    result=subprocess.run([str(EDGE),'--headless','--disable-gpu','--no-first-run','--disable-background-networking',
                        '--user-data-dir='+str(folder/f'profile_{height}'),'--window-size='+str(width)+','+str(height),
                        '--virtual-time-budget=1200','--screenshot='+str(out/f'layout_{width}_{height}.png'),'--dump-dom',file.as_uri()],
                        capture_output=True,encoding='utf-8',check=True,timeout=40)
                    match=re.search(r'<pre id="layoutMetrics"[^>]*>(.*?)</pre>',result.stdout,re.S)
                    self.assertIsNotNone(match,result.stderr[-1000:])
                    m=json.loads(html.unescape(match[1]))
                    self.assertAlmostEqual(m['dockTop']-m['pageBottom'],10,delta=1)
                    self.assertEqual(m['reportedHeight'],790)
                    self.assertTrue(m['focused']);self.assertEqual(m['value'],'500')
                    for key in ('autoLocked','manualUnlocked','widthHeld','lengthHeld','unapplied','applied','selectionHeld','cutBlocked','cutChosen','secondPairChosen','paginationWorks','pairApplied','enterCancelled','keyboardDidNotCreate','oneMouseCreated'):self.assertTrue(m[key],key)
                    self.assertIn('1500',m['result'])
                    self.assertGreater(float(m['length']),0)
                    self.assertGreater(float(m['width']),0)
                    if height==1650:
                        self.assertGreater(m['pageHeight'],1100)
                        self.assertGreater(m['scrollHeight'],0)
                    print(f'Layout {width}x{height}: page {m["pageHeight"]}px, footer gap {m["dockTop"]-m["pageBottom"]}px; focus retained',flush=True)

if __name__=='__main__':unittest.main()
