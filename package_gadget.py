"""Package the already-built engine, native gadget, sources and license notices."""
from pathlib import Path
import shutil
import sys
import zipfile
import json
import importlib.metadata

ROOT=Path(__file__).resolve().parent
from version import VERSION
NAME='ShipoMaster Aspire'
for label_file in ('ShipoMaster_Aspire.lua','ShipoMaster_Aspire.html','README_RU.txt'):
    if VERSION not in (ROOT/label_file).read_text(encoding='utf-8'):
        raise RuntimeError('Version label mismatch: '+label_file)
folder=ROOT/'package'/NAME
if folder.exists():
    # This directory contains only generated staging files, never user projects.
    assert folder.resolve()==(ROOT.resolve()/'package'/NAME)
    shutil.rmtree(folder)
folder.mkdir(parents=True,exist_ok=True)
for name in ('ShipoMaster_Aspire.lua','ShipoMaster_Aspire.html','preview.js','led_calculator.js','cage_ui.js','dialog_ui.js','README_RU.txt','VERIFICATION_RU.txt'):
    shutil.copy2(ROOT/name,folder/name)
shutil.copytree(ROOT/'assets',folder/'assets',dirs_exist_ok=True)
if (ROOT/'development/roof_mounts.png').exists():
    shutil.copy2(ROOT/'development/roof_mounts.png',folder/'ROOF_MOUNTS.png')
if (ROOT/'development/kerf_depth.png').exists():
    shutil.copy2(ROOT/'development/kerf_depth.png',folder/'KERF_DEPTH.png')
if (ROOT/'development/cut_cards.png').exists():
    shutil.copy2(ROOT/'development/cut_cards.png',folder/'CUT_CARDS.png')
runtime=folder/'__runtime';runtime.mkdir(exist_ok=True)
shutil.copy2(ROOT/'bin/ShipoMasterEngine.exe',runtime/'ShipoMasterEngine.exe')
if (folder/'ShipoMasterEngine.exe').exists():
    (folder/'ShipoMasterEngine.exe').replace(runtime/'ShipoMasterEngine.exe')
sources=folder/'sources';sources.mkdir(exist_ok=True)
for name in ('requirements.txt','gadget_updates.py','box_assembly.py','test_box_assembly.py','layout_info.py','test_layout_info.py','dialog_ui.js','test_gadget_updates.py','test_async_update_check.py','test_dialog_ui.js','cage_geometry.py','cage_export.py','cage_pdf.py','cage_drafting.py','test_drafting.py','cage_ui.js','test_cage.py','test_cage_ui.js','version.py','bump_version.py','geometry_worker.py','migrated_geometry.py','joint_locks.py','curved_roof.py','kerf_bending.py','cutter_checks.py','test_geometry.py','test_project_settings.py','test_cutter_checks.py','test_regressions.py','test_joint_locks.py','test_blind_kerf.py','test_engine_cli.py','test_curved_roof_fit.py','test_preview.js','render_roof_mounts.py','render_kerf_depth.py','preview.js','ShipoMaster_Aspire.html','verify_all_modes.py','package_gadget.py'):
    shutil.copy2(ROOT/name,sources/name)
shutil.copy2(ROOT/'test_book_wall_grooves.py',sources/'test_book_wall_grooves.py')
for name in ('test_dialog_layout.py','led_calculator.js','test_led_calculator.js','test_led_calculator.py','round_box.py','test_round_box.py','test_round_joint_locks.py','test_round_seam_relief.py','test_round_seam_count.py','test_round_kerf_limits.py','test_kerf_recommendations.py','test_user_inputs.py','tool_inventory.py','test_tool_inventory.py','test_gadget_notices.py','test_seam_receiver_face.py'):shutil.copy2(ROOT/name,sources/name)
shutil.copy2(ROOT/'audit_cutters.py',sources/'audit_cutters.py')
for name in ('test_samples_browser.py','fit_coupons.py','test_fit_coupons.py','box_passport.py','test_box_passport.py','material_rules.py','test_lid_fit.py','test_through_webs.py','numeric_limits.py','vector_cleanup.py','tool_selection.py','test_maximum_tool.py',
             'test_auto_profile_native.py','test_audit_boundaries.py','test_seam_press_fit.py','test_side_interference.py','material_profiles.py','make_seam_coupon.py','test_material_profiles.py','test_material_fit.py','audit_material_release.py','audit_remaining_materials.py','test_end_kerf_grid.py','test_preview_auto_browser.py','test_auto_kerf_tolerance.py','audit_extended.py','run_test_audit.py'):
    shutil.copy2(ROOT/name,sources/name)
for audit_file,label in [('all_cutters_audit.json','ALL_CUTTERS_AUDIT'),('round_cutters_audit.json','ROUND_CUTTERS_AUDIT'),
                         (f'extended_audit_release_{VERSION.replace(".","_")}.json','EXTENDED_AUDIT')]:
    audit_path=ROOT/'development'/audit_file
    if audit_path.exists():
        audit=json.loads(audit_path.read_text(encoding='utf-8'))
        if audit.get('version')==VERSION and audit.get('counts',{}).get('FAILED')==0:
            shutil.copy2(audit_path,folder/f'{label}_{VERSION}.json')
release_report=ROOT/'docs'/f'RELEASE_CHECK_{VERSION}.md'
if release_report.is_file():
    shutil.copy2(release_report,folder/release_report.name)
    for prefix in ('materials','remaining_materials','material_exe','workflows'):
        report=ROOT/'docs/audits'/f'{prefix}_{VERSION}.json'
        if report.is_file():
            (folder/'audits').mkdir(exist_ok=True)
            shutil.copy2(report,folder/'audits'/report.name)
(sources/'BUILD.txt').write_text('Python 3.11 x64\npip install shapely pyinstaller lupa ezdxf reportlab pypdf\npython -m unittest discover -s . -p test_*.py\npython -m PyInstaller --onefile --noconsole --name ShipoMasterEngine geometry_worker.py\nCopy dist/ShipoMasterEngine.exe to the gadget __runtime folder.\n',encoding='utf-8')
licenses=folder/'LICENSES';licenses.mkdir(exist_ok=True)
for package in ('shapely','numpy','pyinstaller','ezdxf','reportlab','pillow','fonttools','pyparsing','typing_extensions','charset_normalizer'):
    dist=importlib.metadata.distribution(package)
    for item in dist.files or []:
        if ('license' in str(item).lower() or 'copying' in str(item).lower()) and str(item).endswith(('.txt','.rst','.md','LICENSE','COPYING')):
            src=dist.locate_file(item)
            if src.is_file():shutil.copy2(src,licenses/(package+'_'+src.name))
python_license=Path(sys.base_prefix)/'LICENSE.txt'
if python_license.is_file():shutil.copy2(python_license,licenses/'Python_LICENSE.txt')
archive=ROOT/f'ShipoMaster_Aspire_{VERSION}.vgadget'
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
    for path in folder.rglob('*'):
        if path.is_file():z.write(path,path.relative_to(folder.parent))
print(archive)
print('Size:',archive.stat().st_size)
if '--install' in sys.argv:
    target=Path(r'C:\Users\Public\Documents\Vectric Files\Gadgets\Aspire V12.5')/NAME
    shutil.copytree(folder,target,dirs_exist_ok=True)
    if (target/'ShipoMasterEngine.exe').exists():
        (target/'ShipoMasterEngine.exe').replace(target/'__runtime/ShipoMasterEngine.exe')
    print('Installed:',target)
