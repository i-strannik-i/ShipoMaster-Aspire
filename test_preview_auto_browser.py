import html,json,re,subprocess,tempfile,unittest
from pathlib import Path
from geometry_worker import DEFAULTS
from test_dialog_layout import ROOT,EDGE
@unittest.skipUnless(EDGE.exists(),'Edge required')
class AutomaticPreviewBrowserTests(unittest.TestCase):
 def test_round_and_oval_auto_previews_replace_stale_rectangle(self):
  names=['Круглая коробка','Овальная — эллипс','Овальная — прямые боковины']
  for mode,name in zip((9,10,11),names):
   with self.subTest(mode=mode):
    source=(ROOT/'ShipoMaster_Aspire.html').read_text(encoding='utf-8').replace('<head>','<head><base href="'+ROOT.as_uri()+'/">',1)
    config=DEFAULTS|dict(mode=mode,shirina=300,dlinna=420,visota=300,dMaterial=3,DMaterialDna=3,dFreza=3,roof_cut_type=2,kerf_auto_tolerance=True,auto_joints=True)
    script='''<script>
var fixture=%s;
var sel=document.getElementById('mode');sel.add(new Option(%s,%s));
for(var key in fixture){var f=document.getElementById(key);if(f){if(typeof fixture[key]==='boolean')f.checked=fixture[key];else f.value=fixture[key];}}
document.addEventListener('DOMContentLoaded',function(){
 var material=document.getElementById('MaterialProfile');material.add(new Option('Монолитный поликарбонат','0'));material.add(new Option('Фанера','1'));material.selectedIndex=0;chooseMaterialProfile(material);var pc=document.getElementById('SeamInterference').value,pcJoint=document.getElementById('LockInterference').value;material.selectedIndex=1;chooseMaterialProfile(material);var ply=document.getElementById('SeamInterference').value,plyJoint=document.getElementById('LockInterference').value;document.getElementById('SeamInterference').value='0.07';document.getElementById('LockInterference').value='0.12';updateDimensions(true);var manual=document.getElementById('SeamInterference').value,manualJoint=document.getElementById('LockInterference').value;document.getElementById('ApplyMaterialPreset').click();var applied=document.getElementById('LockInterference').value;
 var host=document.getElementById('assemblyPreview');host.innerHTML='<svg>STALE RECTANGLE</svg>';updateDimensions(true);
 var svg=host.querySelector('svg'),m={pc:pc,ply:ply,manual:manual,pcJoint:pcJoint,plyJoint:plyJoint,manualJoint:manualJoint,applied:applied,name:svg&&svg.getAttribute('aria-label'),caption:document.getElementById('previewCaption').textContent,stale:host.innerHTML.indexOf('STALE')>=0,visible:host.getBoundingClientRect().width>0};
 var r=document.createElement('pre');r.id='previewMetrics';r.style.display='none';r.textContent=JSON.stringify(m);document.body.appendChild(r);
});</script>'''%(json.dumps(config,ensure_ascii=False),json.dumps(name,ensure_ascii=False),json.dumps(str(mode)))
    out=ROOT/'output/Preview_Auto';out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as d:
     folder=Path(d);page=folder/'preview.html';page.write_text(source.replace('</body>',script+'</body>'),encoding='utf-8')
     r=subprocess.run([str(EDGE),'--headless','--disable-gpu','--no-first-run','--disable-background-networking','--user-data-dir='+str(folder/'profile'),'--window-size=1000,1200','--virtual-time-budget=1200','--screenshot='+str(out/f'{mode}.png'),'--dump-dom',page.as_uri()],capture_output=True,text=True,encoding='utf-8',timeout=40,check=True)
     match=re.search(r'<pre id="previewMetrics"[^>]*>(.*?)</pre>',r.stdout,re.S);self.assertIsNotNone(match,r.stderr[-500:]);m=json.loads(html.unescape(match[1]))
     self.assertEqual(m['pcJoint'],'0.03');self.assertEqual(m['plyJoint'],'0.10');self.assertEqual(m['manualJoint'],'0.12');self.assertEqual(m['applied'],'0.10');self.assertEqual(m['pc'],'0.03');self.assertEqual(m['ply'],'0.10');self.assertEqual(m['manual'],'0.07');self.assertEqual(m['name'],name);self.assertFalse(m['stale']);self.assertTrue(m['visible']);self.assertIn('высота 300 мм',m['caption'])
if __name__=='__main__':unittest.main()
