"""Independent offset geometry checks for the JavaScript LED calculator."""
import json,subprocess,unittest
from pathlib import Path
from round_box import outline_for_mode
from geometry_worker import build
from verify_all_modes import verify

class LedCalculatorTests(unittest.TestCase):
    def test_inverse_matches_actual_inner_parallel_contour_and_created_dimensions(self):
        cases=[]
        for mode in (9,10,11):
            for width in ((200,) if mode==9 else (200,400)):
                for closed in (False,True):
                    for thickness in (3,6):
                        for tape in (0,6):
                            cases.append(dict(mode=mode,width=width,currentLength=300,thickness=thickness,cutter=3,
                                closed=closed,bridge=5,allowance=.05,strip=1000,gap=10,offset=.5,
                                stripThickness=tape,lineDepth=tape/2,stripWidth=13,height=60,panelThickness=thickness))
        code="const fs=require('fs'),vm=require('vm'),c=vm.createContext({});vm.runInContext(fs.readFileSync('led_calculator.js','utf8'),c);const a=JSON.parse(fs.readFileSync(0,'utf8'));process.stdout.write(JSON.stringify(a.map(o=>c.calculateLedBox(o))));"
        results=json.loads(subprocess.run(['node','-e',code],input=json.dumps(cases),capture_output=True,text=True,check=True).stdout)
        reverse_cases=[o|dict(width=0,currentLength=r['length'],fixedDimension='length') for o,r in zip(cases,results) if o['mode']!=9]
        reverse_results=json.loads(subprocess.run(['node','-e',code],input=json.dumps(reverse_cases),capture_output=True,text=True,check=True).stdout)
        originals=[(o,r) for o,r in zip(cases,results) if o['mode']!=9]
        for (o,forward),reverse in zip(originals,reverse_results):
            self.assertAlmostEqual(reverse['width'],o['width'],places=6)
            self.assertAlmostEqual(reverse['length'],forward['length'],places=6)
            edge=o['bridge']+o['allowance']+o['cutter']/2 if o['closed'] else 0
            contour=outline_for_mode(o['mode'],reverse['width'],reverse['length']).buffer(-edge-o['thickness']-o['offset']-o['lineDepth'])
            self.assertAlmostEqual(contour.exterior.length,1010,delta=.002)
        for o,r in zip(cases,results):
            with self.subTest(mode=o['mode'],width=o['width'],closed=o['closed'],thickness=o['thickness'],tape=o['stripThickness']):
                edge=o['bridge']+o['allowance']+o['cutter']/2 if o['closed'] else 0
                contour=outline_for_mode(o['mode'],r['width'],r['length']).buffer(-edge-o['thickness']-o['offset']-o['lineDepth'])
                self.assertAlmostEqual(contour.exterior.length,1010,delta=.002)
                if o['width']==200 and o['thickness']==3 and o['stripThickness']==6:
                    result=build(dict(mode=o['mode'],shirina=round(r['width'],3),dlinna=round(r['length'],3),
                        visota=60,dMaterial=3,dFreza=3,Zazor=.05,SmeshenieDno=5,bottom_in_grooves=o['closed']))
                    verify(result)
                    self.assertAlmostEqual(result['round_box']['width'],round(r['width'],3))
                    self.assertAlmostEqual(result['round_box']['length'],round(r['length'],3))

    def test_inputs_are_registered_saved_and_packaged_without_fixed_tape_standard(self):
        lua=Path('ShipoMaster_Aspire.lua').read_text(encoding='utf-8')
        self.assertIn("LedThickness=''",lua);self.assertIn("LedWidth=''",lua)
        self.assertIn("dialog:GetCheckBox('LedMidline')",lua)
        self.assertIn("dialog:AddCheckBox('LedMidline'",lua)
        for key in ('LedBoxWidth','LedBoxLength'):self.assertIn("dialog:AddTextField('"+key+"'",lua)
        self.assertEqual(lua.count("Registry('ShipoMasterLED_1')"),2)
        html=Path('ShipoMaster_Aspire.html').read_text(encoding='utf-8')
        for key in ('LedLength','LedGap','LedOffset','LedThickness','LedWidth','LedLine','LedMidline','LedApply'):
            self.assertEqual(html.count('id="'+key+'"'),1)
        self.assertIn("tab('led',this)",html)
        self.assertIn("'led_calculator.js'",Path('package_gadget.py').read_text(encoding='utf-8'))

if __name__=='__main__':unittest.main()
