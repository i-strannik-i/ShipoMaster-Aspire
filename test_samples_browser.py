"""Real HTML sample/passport page and mouse-only creation bridge."""
import html,json,re,subprocess,tempfile,unittest
from pathlib import Path
from test_dialog_layout import ROOT,EDGE


@unittest.skipUnless(EDGE.exists(),'Microsoft Edge is needed')
class SamplesBrowserTests(unittest.TestCase):
    def test_samples_and_passport_controls_and_mouse_only_creation(self):
        source=(ROOT/'ShipoMaster_Aspire.html').read_text(encoding='utf-8').replace('<head>','<head><base href="'+ROOT.as_uri()+'/">',1)
        fixture='''<script>
document.addEventListener('DOMContentLoaded',function(){
 var runs=0;document.getElementById('MouseRun').onclick=function(){runs++;};
 var buttons=document.querySelectorAll('.tab');for(var i=0;i<buttons.length;i++)if(buttons[i].textContent.indexOf('Пробники')>=0)tab('samples',buttons[i]);
 var field=document.getElementById('passport_dir');field.focus();field.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',keyCode:13,bubbles:true,cancelable:true}));
 var before=runs,button=document.getElementById('FitCoupons');
 button.dispatchEvent(new MouseEvent('mousedown',{button:0,buttons:1,bubbles:true}));button.click();button.click();
 var footer=document.getElementById('bottomDock').getBoundingClientRect(),r=button.getBoundingClientRect();
 var m={before:before,runs:runs,visible:r.width>0&&r.top>0&&r.bottom<footer.top,passport:!!document.getElementById('SavePassport'),independent:!!document.getElementById('CouponFitChoice')&&!!document.getElementById('CouponSeamChoice')};
 var p=document.createElement('pre');p.id='sampleMetrics';p.style.display='none';p.textContent=JSON.stringify(m);document.body.appendChild(p);
});</script>'''
        out=ROOT/'output/Samples_UI';out.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp);page=folder/'samples.html';page.write_text(source.replace('</body>',fixture+'</body>'),encoding='utf-8')
            r=subprocess.run([str(EDGE),'--headless','--disable-gpu','--no-first-run','--disable-background-networking',
                '--user-data-dir='+str(folder/'profile'),'--window-size=1000,1050','--virtual-time-budget=1200',
                '--screenshot='+str(out/'samples.png'),'--dump-dom',page.as_uri()],capture_output=True,text=True,encoding='utf-8',timeout=40,check=True)
            match=re.search(r'<pre id="sampleMetrics"[^>]*>(.*?)</pre>',r.stdout,re.S)
            self.assertIsNotNone(match,r.stderr[-1000:]);m=json.loads(html.unescape(match[1]))
            self.assertEqual(m['before'],0);self.assertEqual(m['runs'],1)
            self.assertTrue(m['visible']);self.assertTrue(m['passport']);self.assertTrue(m['independent'])

if __name__=='__main__':unittest.main()
