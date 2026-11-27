"""Independent offset geometry checks for the JavaScript LED calculator."""
import json,subprocess,unittest
from pathlib import Path
from round_box import outline_for_mode
from geometry_worker import build
from verify_all_modes import verify

class LedCalculatorTests(unittest.TestCase):
    def test_cut_pitch_candidates_match_real_contours_and_preserve_edited_dimension(self):
        cases=[]
        for mode in (9,10,11):
            for fixed in ('width','length'):
                for closed in (False,True):
                    for step in (16.5,25):
                        cases.append(dict(mode=mode,fixedDimension=fixed,width=200,currentLength=400,thickness=3,cutter=3,
                            closed=closed,bridge=5,allowance=.05,strip=0,gap=10,offset=1,stripThickness=6,lineDepth=3,
                            stripWidth=13,height=40,panelThickness=3,cutStep=step))
        code="const fs=require('fs'),vm=require('vm'),c=vm.createContext({});vm.runInContext(fs.readFileSync('led_calculator.js','utf8'),c);const a=JSON.parse(fs.readFileSync(0,'utf8'));process.stdout.write(JSON.stringify(a.map(o=>c.calculateLedCutOptions(o,o.cutStep))));"
        outputs=json.loads(subprocess.run(['node','-e',code],input=json.dumps(cases),capture_output=True,text=True,check=True).stdout)
        altered=[o|{'strip':99999} for o in cases]
        again=json.loads(subprocess.run(['node','-e',code],input=json.dumps(altered),capture_output=True,text=True,check=True).stdout)
        self.assertEqual(outputs,again,'Desired strip length must not affect cut-pitch sizing')
        for o,cut in zip(cases,outputs):
            edge=o['bridge']+o['allowance']+o['cutter']/2 if o['closed'] else 0
            inset=edge+o['thickness']+o['offset']+o['lineDepth']
            original=outline_for_mode(o['mode'],o['width'],o['width'] if o['mode']==9 else o['currentLength']).buffer(-inset)
            self.assertAlmostEqual(cut['requiredStrip'],original.exterior.length-o['gap'],delta=.002)
            for item in cut['items']:
                self.assertAlmostEqual(item['length'],item['segments']*o['cutStep'])
                for variant in item['variants']:
                    self.assertIsNotNone(variant['result']);r=variant['result']
                    contour=outline_for_mode(o['mode'],r['width'],r['length']).buffer(-inset)
                    self.assertAlmostEqual(contour.exterior.length,item['length']+o['gap'],delta=.002)
                    if o['mode']!=9:self.assertAlmostEqual(r['length'] if variant['fixedDimension']=='length' else r['width'],400 if variant['fixedDimension']=='length' else 200)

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
        for key in ('LedLength','LedCutStep','LedGap','LedOffset','LedThickness','LedWidth','LedLine','LedMidline','LedApply'):
            self.assertEqual(html.count('id="'+key+'"'),1)
        self.assertIn("tab('led',this)",html)
        self.assertEqual(lua.count("LedCutStep='0'"),2)
        self.assertIn("'led_calculator.js'",Path('package_gadget.py').read_text(encoding='utf-8'))

if __name__=='__main__':unittest.main()
