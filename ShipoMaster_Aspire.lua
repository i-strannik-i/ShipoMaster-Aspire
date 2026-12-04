-- VECTRIC LUA SCRIPT
-- ShipoMaster Aspire 1.12.25 / Aspire 12.5
-- Geometry provenance is documented in README_RU.txt and the engine sources.

local VERSION = '1.12.25'
local TITLE = 'ШипоМастер Aspire ' .. VERSION
local script_dir = ''
local update_pending = nil
local settings_saved = false
local tool_picker_ready = false
local applying_auto_profile = false
local last_joint_signature = nil
local notice_dialog = nil
local notice_sequence = 0
local function notify(text)
  if notice_dialog then
    notice_sequence=notice_sequence+1
    notice_dialog:UpdateLabelField('dialog_notice',tostring(text))
    notice_dialog:UpdateTextField('dialog_notice_sequence',tostring(notice_sequence))
  else MessageBox(text) end
end
local number_defaults = {material_kind=0,
  shirina=100, dlinna=200, visota=100, dFreza=4, dMaterial=9, KerfToolDiameter=0,kerf_tool_type=0,
  DMaterialDna=9, Zazor=0.2, WallBridge=8, LockInterference=0.1, SeamInterference=0.1, DlinaShipa=20, KolPoVisote=3,
  KolPoShirine=3, KolPoDlinne=3, KolPeregorodokPoDline=0,
  KolPeregorodokPoShirine=0, TolshinaPeregorodok=9,
  VisotaPeregorodok=100, SmeshenieDno=8, SmeshenieKr=3,
  RazmerPror=100, ProrKolPoShirine=3, ProrMezduLin=10,
  ProrMezduParal=5, ProrRasstOtKraya=50, RoofRadius=50, RoofThickness=4, BendFactor=0.5, RoofInset=8, RoofOverhang=8, KerfRemaining=1, KerfTolerance=0.2, KerfMinWeb=1, roof_cut_type=-1
}
local cage_defaults = {
  CageWidth=600,
  CageDepth=500,
  CageHeight=1000,
  CageTubeA=20,
  CageTubeB=30,
  CageTubeWall=1,
  CageSaw=3,
  CagePanelT=3,
  CageShelfT=6,
  CageDividerT=4,
  CageShelves=1,
  CagePartitions=0,
  CagePassage=80,
  CageTrayT=3,
  CageTrayHeight=40,
  CageGuide=12.5,
  CageClearance=2,
  CageShelfLevels='',
  CageBoltHole=5.5,
  CageScrewPilot=2.5,
  CageScrewDiameter=3.5,
  CageHoleEnd=20,
  CageBoltStagger=10,
  CagePlateT=3,
  CageVentDiameter=0,
  CageVentPitch=25,
  CageLayoutWidth=1500,
  CageInsertHole=7,
  CageInsertEnvelope=9,
  CageInsertDepth=10,
  CageInsertHead=1,
  CageInsertGripMin=0.5,
  CageInsertGripMax=3,
  CageFastenerHeadHeight=5,
  CagePdfWidth=210,
  CagePdfHeight=297,
}
local bool_defaults = {lid_removable=false,divider_removable=false,kerf_auto_tolerance=true,bottom_same=true, divider_same=true, height_same=true, centered=true, auto_joints=true, radius_auto=true,roof_same=true,roof_hinge=true,kerf_auto_remaining=true,bottom_in_grooves=false,walls_in_grooves=false,joint_locks=true,profile_db=false,kerf_db=false,kerf_same_tool=true,auto_profile_tool=false}
local modes = {
  'Простой', 'Простой с перегородками', 'С дном в пазы',
  'С дном в пазы с перегородками', 'Шип-паз под крышку',
  'Книжка с прорезями', 'Прямоугольник с прорезями', 'Дно и крышка в пазы', 'Изогнутая крышка', 'Круглая коробка', 'Овальная — эллипс', 'Овальная — прямые боковины'
}
local roof_mounts = {'С отступом в закрытые пазы торцов', 'Накладная с фиксаторами'}
local joints = {'По длине паза', 'По количеству пазов'}

local function project_thickness()
  if not VectricJob().Exists then
    notify('Сначала создайте или откройте проект Aspire и задайте Thickness (Z) в Job Setup.')
    return nil
  end
  local material = MaterialBlock()
  local thickness = material.Thickness * (material.InMM and 1 or 25.4)
  if thickness~=thickness or thickness <= 0 or thickness>10000 then notify('Задайте положительную толщину материала до 10000 мм в Job Setup.');return nil end
  return thickness
end

local function smart_joints(dialog,o)
  if o.mode==6 then
    o.count_mode=1;dialog:UpdateDropDownListValue('count_mode',joints[2])
    for _,key in ipairs({'KolPoVisote','KolPoDlinne','KolPoShirine'}) do o[key]=1;dialog:UpdateTextField(key,'1') end
    return true
  end
  local function number(key)
    local n = tonumber((tostring(o[key]):gsub(',','.')))
    if not n or n ~= n or n <= 0 or n > 10000 then return nil end
    return n
  end
  local t = o.dMaterial
  local cutter = tonumber((tostring(o.dFreza):gsub(',','.')))
  local gap = tonumber((tostring(o.Zazor):gsub(',','.')))
  if not cutter or cutter < 0 or not gap or gap < 0 or gap > 1 then
    notify('Проверьте диаметр фрезы и зазор.');return false
  end
  local minimum = math.max(t,2*cutter+2*gap)
  local target = math.max(2*t,3*cutter+2*gap)
  local bottom = o.bottom_same and t or number('DMaterialDna')
  if not bottom then notify('Проверьте толщину дна.');return false end
  local widths,counts = {},{}
  for _,axis in ipairs({{'visota','KolPoVisote'},{'dlinna','KolPoDlinne'},{'shirina','KolPoShirine'}}) do
    local span = number(o.mode==9 and axis[1]=='dlinna' and 'shirina' or axis[1])
    if not span then notify('Задайте положительные размеры ящика.');return false end
    if o.mode>=9 and o.mode<=11 and axis[1]=='shirina' then
      local k=tonumber((tostring(o.BendFactor):gsub(',','.'))) or 0.5
      local edge=0
      if o.bottom_in_grooves then edge=(number('SmeshenieDno') or 0)+gap+cutter/2 end
      if o.mode==9 then span=2*math.pi*(span/2-edge-t+k*t)
      else
        local length=number('dlinna')
        if not length then notify('Задайте положительную длину овала.');return false end
        local a,b=span/2,length/2
        if o.mode==10 then
          local h=((a-b)/(a+b))^2
          span=math.pi*(a+b)*(1+3*h/(10+math.sqrt(4-3*h)))
        else span=2*math.abs(span-length)+math.pi*math.min(span,length) end
        span=span-2*math.pi*(edge+(1-k)*t)
      end
      if tonumber(o.roof_cut_type)==2 then
        local remaining=o.kerf_auto_remaining and .15*t or number('KerfRemaining')
        if remaining and remaining<t then
          local width=number('shirina');local length=o.mode==9 and width or number('dlinna')
          local small,large=math.min(width,length)/2,math.max(width,length)/2
          local head_depth=math.max(cutter+2*gap,t,cutter+.1)
          local depth=math.max(3*t,3*cutter+2*gap,head_depth+cutter+.1)
          local land=depth+math.max(2*t,2*cutter)
          local radius=(o.mode==10 and large*large/small or small)-edge-(1-k)*t
          if radius>0 then
            local turn=o.mode==11 and 2*math.max(0,land-math.abs(width-length)/2)/radius or 2*land/radius
            span=span+(1-k)*(t-remaining)*(2*math.pi-turn)
          end
        end
      end
    end
    if axis[1] == 'visota' then
      if o.mode == 0 or o.mode == 1 or (o.mode == 8 and not o.bottom_in_grooves) then span = span-bottom end
      if o.mode == 4 then span = span-2*bottom end
    end
    local limit = math.min(100,math.floor((span/minimum-1)/2))
    if o.mode>=9 and o.mode<=11 and axis[1]=='visota' then
      local neck=math.max(2*t,2*cutter+2*gap)
      local head=neck+2*math.max(cutter+gap,t)
      local usable=span-2*(bottom+gap+cutter)
      local seam_limit=math.floor((usable+1e-9)/(head+cutter+math.max(.1,2*gap)))
      limit=math.min(limit,seam_limit)
    end
    if limit < 1 then notify('Для этих размеров не помещается соединение: увеличьте габарит или уменьшите фрезу.');return false end
    local best,score = 1,math.huge
    for count=1,limit do
      local width = span/(2*count+1)
      local delta = math.abs(width-target)
      if delta < score then best,score = count,delta end
    end
    counts[axis[2]] = best
    widths[#widths+1] = span/(2*best+1)
  end
  -- Commit the suggestion only after all axes have passed validation.
  for key,count in pairs(counts) do o[key]=count;dialog:UpdateTextField(key,tostring(count)) end
  o.count_mode = 1
  dialog:UpdateDropDownListValue('count_mode',joints[2])
  dialog:UpdateLabelField('joint_summary',string.format('Подбор: высота %d, длина %d, ширина %d. Ориентир ширины: %.1f / %.1f / %.1f мм.',o.KolPoVisote,o.KolPoDlinne,o.KolPoShirine,widths[1],widths[2],widths[3]))
  return true
end

local function field_values(dialog)
  local o = {}
  for k,_ in pairs(number_defaults) do o[k] = dialog:GetTextField(k) end
  for k,_ in pairs(bool_defaults) do o[k] = dialog:GetCheckBox(k) end
  o.material_kind=dialog:GetDropDownListValue('MaterialProfile')=='Фанера' and 1 or 0
  o.mode = 2
  local selected = dialog:GetDropDownListValue('mode')
  for i,value in ipairs(modes) do if value == selected then o.mode = i-1 end end
  o.count_mode = dialog:GetDropDownListValue('count_mode') == joints[2] and 1 or 0
  o.roof_mount = 0
  for i,value in ipairs(roof_mounts) do if dialog:GetDropDownListValue('roof_mount')==value then o.roof_mount=i-1 end end
  return o
end
local function joint_signature(o)
  local keys,values={},{}
  for key,_ in pairs(number_defaults) do
    local unrelated=o.mode>=9 and (key:match('^Pror') or key=='RazmerPror' or key=='RoofRadius' or key=='RoofThickness' or key=='SmeshenieKr' or key=='WallBridge')
    if not unrelated and key~='DlinaShipa' then keys[#keys+1]=key end
  end
  table.sort(keys)
  for _,key in ipairs(keys) do
    local raw=o[key]
    if key=='DMaterialDna' and o.bottom_same or key=='TolshinaPeregorodok' and o.divider_same or key=='RoofThickness' and o.roof_same then raw=o.dMaterial end
    if key=='VisotaPeregorodok' and o.height_same then raw=o.visota end
    if key=='RoofRadius' and o.radius_auto then local width=tonumber((tostring(o.shirina):gsub(',','.')));if width then raw=width/2 end end
    if key=='KerfRemaining' and o.kerf_auto_remaining then
      local stock=o.mode==8 and (o.roof_same and o.dMaterial or o.RoofThickness) or o.dMaterial
      stock=tonumber((tostring(stock):gsub(',','.')));if stock then raw=.15*stock end
    end
    local number=tonumber((tostring(raw):gsub(',','.')))
    values[#values+1]=key..'='..(number and string.format('%.12g',number) or tostring(raw))
  end
  keys={};for key,_ in pairs(bool_defaults) do keys[#keys+1]=key end;table.sort(keys)
  for _,key in ipairs(keys) do values[#values+1]=key..'='..tostring(o[key]) end
  values[#values+1]=tostring(o.mode);values[#values+1]=tostring(o.roof_mount)
  return table.concat(values,'|')
end

local auto_profile_tool,auto_profile_holder
local function current_tool(dialog,role)
  if role=='profile' and auto_profile_tool then return auto_profile_tool end
  return dialog:GetTool(role=='profile' and 'ProfileToolPicker' or 'KerfToolPicker')
end
local function read_fields(dialog,force_auto)
  local thickness = project_thickness()
  if not thickness then return nil end
  local o = field_values(dialog)
  o.tool_inventory_mode='database'
  o.tool_db_path=type(GetToolDatabaseLocation)=='function' and GetToolDatabaseLocation() or ''
  local tool_registry=Registry('ShipoMasterAspire_1')
  o.profile_geometry_id=o.profile_db and tool_registry:GetString('profile_tool__geomId','') or ''
  for _,role in ipairs({'profile','kerf'}) do
    if tool_picker_ready and o[role..'_db'] and not (role=='kerf' and o.kerf_same_tool) then
      local tool=current_tool(dialog,role)
      if not tool then notify('Выберите фрезу '..(role=='profile' and 'контуров' or 'пропилов')..' в Tool Database.');return nil end
      local allowed=tool.ToolType==Tool.END_MILL or role=='kerf' and tool.ToolType==Tool.BALL_NOSE
      if not allowed then notify('Контуры: End Mill. Пропилы: End Mill или Ball Nose.');return nil end
      local diameter=tool.ToolDia*(tool.InMM and 1 or 25.4)
      if diameter~=diameter or diameter<=0 or diameter>100 then
        notify('В Tool Database задайте диаметр фрезы больше 0 и не более 100 мм.');return nil
      end
      if role=='profile' then
        o.dFreza=diameter;dialog:UpdateTextField('dFreza',tostring(diameter))
        if type(tool.Stepdown)=='number' then o.profile_stepdown=tool.Stepdown*(tool.InMM and 1 or 25.4) end
        if type(tool.FeedRate)=='number' then o.profile_feed_rate=tool.FeedRate end
        if type(tool.PlungeRate)=='number' then o.profile_plunge_rate=tool.PlungeRate end
        if type(tool.RateUnits)=='number' then o.profile_rate_units=tool.RateUnits end
        if type(tool.SpindleSpeed)=='number' then o.profile_spindle_speed=tool.SpindleSpeed end
      else
        o.KerfToolDiameter=diameter;o.kerf_tool_type=tool.ToolType==Tool.BALL_NOSE and 1 or 0
        dialog:UpdateTextField('KerfToolDiameter',tostring(diameter));dialog:UpdateTextField('kerf_tool_type',tostring(o.kerf_tool_type))
      end
    end
  end
  if o.kerf_same_tool then o.KerfToolDiameter=0;o.kerf_tool_type=0 end
  o.dMaterial = thickness
  dialog:UpdateTextField('dMaterial',tostring(thickness))
  if not o.auto_profile_tool and o.mode>=9 and o.mode<=11 then
    local function numeric(v) return tonumber((tostring(v):gsub(',','.'))) end
    local stock=(o.bottom_in_grooves or o.bottom_same) and thickness or numeric(o.DMaterialDna)
    local diameter,gap=numeric(o.dFreza),numeric(o.Zazor)
    if stock and diameter and gap and diameter>0 then
      local minimum=math.max(0,math.ceil((diameter+.1-stock)*50-1e-8)/100)
      if minimum<=1 and gap>=0 and gap<minimum then
        o.Zazor=minimum;dialog:UpdateTextField('Zazor',tostring(minimum))
      end
    end
  end
  if o.mode==8 then
    if o.radius_auto then
      local width=tonumber((tostring(o.shirina):gsub(',','.')))
      if width then o.RoofRadius=width/2;dialog:UpdateTextField('RoofRadius',tostring(o.RoofRadius)) end
    end
    if o.roof_same then o.RoofThickness=thickness;dialog:UpdateTextField('RoofThickness',tostring(thickness)) end
  end
  if o.auto_joints or force_auto then
    if o.auto_joints and o.auto_profile_tool then
      -- The current tool may be too large. Let the worker choose the tool
      -- before solving counts, rather than rejecting a smaller valid tool.
      dialog:UpdateLabelField('joint_summary','Автоподбор количества выполняется вместе с подбором фрезы.')
      return o
    end
    if not force_auto and last_joint_signature==joint_signature(o) then return o end
    if not smart_joints(dialog,o) then return nil end
  else
    dialog:UpdateLabelField('joint_summary','Ручные значения пазов. Кнопка «Подобрать» предложит новый расчёт.')
  end
  return o
end

function OnLuaButton_SuggestJoints(dialog)
  return read_fields(dialog,true) ~= nil
end

local function save_fields(o)
  local reg = Registry('ShipoMasterAspire_1')
  for k,_ in pairs(number_defaults) do
    local project_value=k=='dMaterial' or k=='DMaterialDna' and o.bottom_same or
      k=='TolshinaPeregorodok' and o.divider_same or k=='RoofThickness' and o.roof_same
    if not project_value then reg:SetString(k,tostring(o[k])) end
  end
  for k,_ in pairs(bool_defaults) do reg:SetBool(k,o[k]) end
  reg:SetInt('mode',o.mode)
  reg:SetInt('count_mode',o.count_mode)
  reg:SetInt('roof_mount',o.roof_mount)
end

local function tool_selected(dialog,role)
  if role=='profile' and not applying_auto_profile then auto_profile_tool=nil;auto_profile_holder=nil end
  if applying_auto_profile then return true end
  local picker=role=='profile' and 'ProfileToolPicker' or 'KerfToolPicker'
  local tool=dialog:GetTool(picker)
  if not tool then return true end
  dialog:UpdateCheckBox(role..'_db',true)
  if role=='kerf' then dialog:UpdateCheckBox('kerf_same_tool',false) end
  tool.ToolDBId:SaveDefaults('ShipoMasterAspire_1',role..'_tool_')
  local o=read_fields(dialog)
  dialog:UpdateLabelField('kerf_tool_hint','Инструмент изменён. Нажмите «Проверить и подобрать фрезы».')
  if o then
    save_fields(o);settings_saved=true
    if o.auto_profile_tool and type(OnLuaButton_CheckKerfTool)=='function' then OnLuaButton_CheckKerfTool(dialog) end
  end
  return true
end
function OnToolPicker_ProfileToolPicker(dialog) return tool_selected(dialog,'profile') end
function OnToolPicker_KerfToolPicker(dialog) return tool_selected(dialog,'kerf') end

local function apply_auto_profile(dialog,o,result)
  if result.cage then return true end
  local selected=result.profile_selection
  if not selected then
    if o.auto_profile_tool then notify('Движок не вернул результат автоподбора фрезы. Детали не добавлены.');return false end
    return true
  end
  local original=current_tool(dialog,'profile')
  local previous_holder=auto_profile_holder
  applying_auto_profile=true
  local ok,problem=pcall(function()
    local tool=original
    if o.profile_geometry_id~=selected.geometry_id then
      local reg=Registry('ShipoMasterAspire_1')
      reg:SetString('auto_profile_candidate__geomId',selected.geometry_id)
      -- Aspire 12.5 has no UpdateToolPickerField; GetTool from ToolDatabase
      -- also returns nil for saved geometry IDs. A non-displayed picker loads
      -- the real contextual tool using the same supported path as main().
      local holder=HTML_Dialog(false,'file:'..script_dir..'\\ShipoMaster_Aspire.html',900,790,TITLE)
      holder:AddLabelField('ProfileToolName','')
      holder:AddToolPicker('ProfileToolPicker','ProfileToolName',ToolDBId('ShipoMasterAspire_1','auto_profile_candidate_'))
      holder:AddToolPickerValidToolType('ProfileToolPicker',Tool.END_MILL)
      tool=holder:GetTool('ProfileToolPicker')
      auto_profile_holder=holder
    end
    if not tool or tool.ToolType~=Tool.END_MILL then error('В базе не найден выбранный End Mill.') end
    local factor=tool.InMM and 1 or 25.4
    if math.abs(tool.ToolDia*factor-selected.diameter)>1e-6 then error('Диаметр записи базы изменился.') end
    local parameters=selected.parameters or {}
    local actual={stepdown_mm=tool.Stepdown and tool.Stepdown*factor,feed_rate=tool.FeedRate,
      plunge_rate=tool.PlungeRate,rate_units=tool.RateUnits,spindle_speed=tool.SpindleSpeed}
    for key,value in pairs(parameters) do
      if value~=nil and (type(actual[key])~='number' or math.abs(actual[key]-value)>1e-6) then error('Параметры фрезы в Tool Database изменились. Повторите проверку.') end
    end
    tool.ToolDBId:SaveDefaults('ShipoMasterAspire_1','profile_tool_')
    auto_profile_tool=tool
    o.profile_geometry_id=selected.geometry_id;o.dFreza=selected.diameter;o.profile_db=true
    o.Zazor=selected.effective_gap
    for key,value in pairs(parameters) do o['profile_'..(key=='stepdown_mm' and 'stepdown' or key)]=value end
    dialog:UpdateTextField('dFreza',tostring(o.dFreza));dialog:UpdateTextField('Zazor',tostring(o.Zazor))
    dialog:UpdateCheckBox('profile_db',true)
    dialog:UpdateLabelField('ProfileToolName',selected.name)
    if o.auto_joints and result.options then
      for _,key in ipairs({'KolPoVisote','KolPoDlinne','KolPoShirine'}) do
        o[key]=result.options[key];dialog:UpdateTextField(key,tostring(o[key]))
      end
      o.count_mode=1;dialog:UpdateDropDownListValue('count_mode',joints[2])
    end
  end)
  if not ok then auto_profile_holder=previous_holder end
  applying_auto_profile=false
  if not ok then notify('Не удалось применить автоподбор. Детали не добавлены.\n'..tostring(problem));return false end
  result.profile_selection_message=string.format('Авто: %s. Максимальный подходящий диаметр до %g мм из набора «%s».',selected.name,selected.stock_limit,selected.scope)
  if selected.effective_gap>selected.required_gap+.00001 then
    result.profile_selection_message=result.profile_selection_message..string.format('\nПрибавка сохранена: %g мм с каждой стороны; минимальная для прохода — %g мм.',selected.effective_gap,selected.required_gap)
  end
  return true
end

local function calculate(o, export_dir, dialog, quiet_errors)
  -- All numeric inputs are in a data file; none is interpolated into a command.
  if o.task~='update_check' and o.task~='update_download' then
    local job=VectricJob()
    if job.Exists and job.Width and job.Height then
      local unit=job.InMM and 1 or 25.4
      o.info_sheet_width=job.Width*unit;o.info_sheet_height=job.Height*unit
    end
  end
  local request = os.tmpname()
  local output = request .. '.lua'
  local file,err = io.open(request,'w')
  if not file then notify('Не удалось записать параметры: '..tostring(err));return nil end
  for k,v in pairs(o) do file:write(k,'=',tostring(v):gsub('[\r\n]',''), '\n') end
  if export_dir then file:write('export_dir=',export_dir:gsub('[\r\n]',''),'\n') end
  file:close()
  local exe = script_dir .. '\\__runtime\\ShipoMasterEngine.exe'
  os.execute('""' .. exe .. '" "' .. request .. '" "' .. output .. '""')
  local loader,load_error = loadfile(output)
  if not loader then
    notify('Расчёт не завершён. Проверьте наличие ShipoMasterEngine.exe рядом с гаджетом.\n'..tostring(load_error))
    return nil
  end
  local success,result = pcall(loader)
  os.remove(request)
  os.remove(output)
  os.remove(request .. '.json')
  if not success or not result.ok then
    if dialog and success then dialog:UpdateLabelField('tool_status',result.error) end
    if dialog and (quiet_errors or success and result.cutter_role=='kerf') then
      dialog:UpdateLabelField('kerf_tool_hint',success and result.error or tostring(result))
    end
    if not quiet_errors then notify(success and result.error or tostring(result)) end
    return nil
  end
  if dialog then
    if not apply_auto_profile(dialog,o,result) then return nil end
    if o.auto_joints and result.options then
      for _,key in ipairs({'KolPoVisote','KolPoDlinne','KolPoShirine'}) do
        o[key]=result.options[key];dialog:UpdateTextField(key,tostring(o[key]))
      end
      if result.automatic_count_adjustment then
        dialog:UpdateLabelField('joint_summary',string.format('Для прохода фрезы количество подобрано повторно: высота %d, длина %d, ширина %d.',o.KolPoVisote,o.KolPoDlinne,o.KolPoShirine))
      end
    end
    if result.round_box and o.auto_joints then
      o.KolPoVisote=result.round_box.seam.count
      dialog:UpdateTextField('KolPoVisote',tostring(o.KolPoVisote))
      o.KolPoShirine=result.round_box.tab_count
      dialog:UpdateTextField('KolPoShirine',tostring(o.KolPoShirine))
      dialog:UpdateLabelField('joint_summary',string.format('Замков стыка по высоте: %d. Шипов по окружности: %d. Пропилы согласованы с обеими фрезами.',o.KolPoVisote,o.KolPoShirine))
    end
    local d=tonumber((tostring(o.dFreza):gsub(',','.')))
    dialog:UpdateLabelField('tool_status',d==0 and 'Диаметр 0: геометрия без проверки доступности фрезой.' or string.format('Фреза %g мм: проверка ширины пазов и сохранения перемычек пройдена.',d))
    if not result.cage and o.auto_joints then last_joint_signature=joint_signature(o) end
    -- Native field updates do not reliably emit HTML input/change events.
    -- Persist the accepted final tool/counts, rather than the pre-check draft.
    if not result.cage then save_fields(o);settings_saved=true end
  end
  os.remove(request .. '.log')
  return result
end

function OnLuaButton_CheckCutter(dialog)
  local o=read_fields(dialog)
  if o then calculate(o,nil,dialog) end
  return true
end

local function choose_cutter(dialog,diameter)
  dialog:UpdateCheckBox('auto_profile_tool',false)
  dialog:UpdateCheckBox('profile_db',false)
  dialog:UpdateLabelField('ProfileToolName','Ручной диаметр, End Mill')
  dialog:UpdateTextField('dFreza',tostring(diameter))
  OnLuaButton_CheckCutter(dialog)
  return true
end
function OnLuaButton_Tool2(dialog) return choose_cutter(dialog,2) end
function OnLuaButton_Tool3(dialog) return choose_cutter(dialog,3) end
function OnLuaButton_Tool4(dialog) return choose_cutter(dialog,4) end
function OnLuaButton_Tool6(dialog) return choose_cutter(dialog,6) end

-- Native Aspire layers describe the machining side, not the part name.
local function machining_layer(outline, thickness, stock)
  local name
  if outline.operation == 'blind_kerf' then
    return ('ON_' .. outline.layer):upper()
  elseif outline.operation == 'drill' then
    name = 'DRILL'
  elseif not outline.closed then
    name = 'ON'
  elseif outline.hole then
    name = 'IN'
  else
    name = 'OUT'
  end
  if thickness and math.abs(thickness-stock) > 0.001 then
    name = name .. '_T_' .. string.format('%.4g',thickness) .. 'MM'
  end
  return name
end

local function set_machining_colour(layer,name)
  -- SDK COLORREF = red + 256*green + 65536*blue (not HTML RGB order).
  local colour=0
  if name=='OUT' or name:match('^OUT_T_') then colour=16711680 -- #0000ff
  elseif name=='IN' or name:match('^IN_T_') then colour=16776960 -- #00ffff
  elseif name=='ON' or name:match('^ON_') then colour=32768 -- #008000
  elseif name=='DRILL' or name:match('^DRILL_T_') then colour=33023 end -- #ff8000
  layer.Colour=colour
end

local function add_vectors(result)
  local job = VectricJob()
  local resized = nil
  if not job.Exists then
    local bounds = Box2D()
    bounds:Merge(Point2D(0,0))
    bounds:Merge(Point2D(result.width,result.height))
    if not CreateNewJob('ShipoMaster Aspire '..VERSION,bounds,result.thickness,true,true) then
      notify('Не удалось создать документ Aspire.');return false
    end
    job = VectricJob()
  else
    local scale = job.InMM and 1 or 1/25.4
    if job.Width+0.001 < result.width*scale or job.Height+0.001 < result.height*scale then
      local width = math.max(job.Width,result.width*scale)
      local height = math.max(job.Height,result.height*scale)
      local sheets = job.SheetManager
      -- SDK V12: resize only the active sheet; false preserves object sizes.
      -- Use the actual sheet thickness, not the thickest generated component.
      sheets:ResizeSheet(sheets.ActiveSheetId,width,height,MaterialBlock().Thickness,false)
      job = VectricJob()
      if job.Width+0.001 < width or job.Height+0.001 < height then
        notify('Aspire не применил новый размер листа. Детали не добавлены.');return false
      end
      resized = string.format(' Лист увеличен до %.1f × %.1f мм.',job.Width/scale,job.Height/scale)
    end
  end
  local scale = job.InMM and 1 or 1/25.4
  local stock = MaterialBlock().Thickness / scale
  local pending = {}
  -- Create all native vectors before attaching them to the job.
  for _,part in ipairs(result.parts) do
    for _,outline in ipairs(part.contours) do
      local points = outline.points
      local contour = Contour(0.0)
      contour:AppendPoint(Point2D(job.MinX+points[1][1]*scale, job.MinY+points[1][2]*scale))
      for i=2,#points do
        contour:LineTo(Point2D(job.MinX+points[i][1]*scale, job.MinY+points[i][2]*scale))
      end
      local layer_name = machining_layer(outline,part.thickness,stock)
      pending[#pending+1] = {object=CreateCadContour(contour), layer=layer_name}
    end
  end
  if result.info then
    for _,outline in ipairs(result.info.contours) do
      local contour=Contour(0.0)
      contour:AppendPoint(Point2D(job.MinX+outline.points[1][1]*scale,job.MinY+outline.points[1][2]*scale))
      for i=2,#outline.points do contour:LineTo(Point2D(job.MinX+outline.points[i][1]*scale,job.MinY+outline.points[i][2]*scale)) end
      pending[#pending+1]={object=CreateCadContour(contour),layer='INFO',info=true}
    end
  end
  job.Selection:Clear()
  local layers={}
  for _,entry in ipairs(pending) do
    local layer = layers[entry.layer]
    if not layer then
      layer=job.LayerManager:GetLayerWithName(entry.layer)
      layer.Name=entry.layer;set_machining_colour(layer,entry.layer);layers[entry.layer]=layer
    end
    layer:AddObject(entry.object,true)
    if not entry.info then job.Selection:Add(entry.object,true,false) end
  end
  job:Refresh2DView()
  return true,resized
end

local function box_signature(o)
  local keys={};for k,_ in pairs(number_defaults) do keys[#keys+1]=k end
  for k,_ in pairs(bool_defaults) do keys[#keys+1]=k end
  for _,k in ipairs({'mode','count_mode','roof_mount'}) do keys[#keys+1]=k end
  table.sort(keys);local values={}
  for _,k in ipairs(keys) do
    local v=o[k];local n=tonumber((tostring(v):gsub(',','.')))
    values[#values+1]=k..'='..(n and string.format('%.8g',n) or tostring(v))
  end
  return 'version='..VERSION..'|'..table.concat(values,'|')
end
local function active_sheet_key(job)
  -- ActiveSheetId is a raw SDK UUID: luabind does not define tostring for it.
  local id=luaUUID()
  id:SetId(job.SheetManager.ActiveSheetId)
  return id:AsString()
end
local function remember_passport(result,dialog)
  if not result.passport or not result.passport_json then return end
  local reg=Registry('ShipoMasterPassport_1')
  local ok,err=pcall(function()
    reg:SetString('bundle_id',result.passport.bundle_id)
    reg:SetString('passport_json',result.passport_json)
    reg:SetString('sheet',active_sheet_key(VectricJob()))
  end)
  dialog:UpdateLabelField('passport_status',ok and ('Последний комплект: '..result.passport.bundle_id..' · '..result.passport.engine_version) or ('Паспорт не сохранён: '..tostring(err)))
end
function OnLuaButton_SavePassport(dialog)
  local reg=Registry('ShipoMasterPassport_1')
  if reg:GetString('sheet','')~=active_sheet_key(VectricJob()) or reg:GetString('passport_json','')=='' then
    notify('Сначала создайте комплект или пробники на текущем листе.');return true
  end
  local folder=dialog:GetTextField('passport_dir')
  if not folder or folder:match('^%s*$') then notify('Выберите папку для паспорта.');return true end
  local result=calculate({task='save_passport',passport_data=reg:GetString('passport_json',''),passport_dir=folder},nil,nil)
  if result then
    reg:SetString('folder',folder)
    dialog:UpdateLabelField('passport_status','Сохранено: '..result.passport_path)
  end
  return true
end
local function remember_box_layout(result,o)
  local job=VectricJob();if not job.SheetManager then return end
  local reg=Registry('ShipoMasterAssembly_1')
  reg:SetString('sheet',active_sheet_key(job))
  reg:SetString('signature',box_signature(o))
  reg:SetString('bundle_id',result.passport and result.passport.bundle_id or '')
  reg:SetString('has_samples','0')
  for k,v in pairs({x=job.MinX,y=job.MinY,width=result.width,height=result.height}) do reg:SetString(k,tostring(v)) end
end
function OnLuaButton_BoxAssembly(dialog)
  local o=read_fields(dialog);if not o then return true end
  local job=VectricJob();local reg=Registry('ShipoMasterAssembly_1')
  local same_sheet=reg:GetString('sheet','')==active_sheet_key(job)
  if same_sheet and reg:GetString('signature','')~=box_signature(o) then
    notify('Параметры изменены после создания деталей. Сначала создайте новую раскладку, затем сборочный чертёж.');return true
  end
  o.task='box_assembly';local result=calculate(o,nil,dialog);if not result then return true end
  local expected=reg:GetString('bundle_id','')
  if same_sheet and expected~='' and result.passport and expected~=result.passport.bundle_id then
    notify('Паспорт расчёта не совпадает с созданной раскладкой. Сначала пересоздайте комплект.');return true
  end
  local scale=job.InMM and 1 or 1/25.4;local gap=20*scale
  local oldMinX,oldMinY,oldMaxX,oldMaxY=job.MinX,job.MinY,job.MinX+job.Width,job.MinY+job.Height
  local baseX=same_sheet and tonumber(reg:GetString('x','')) or nil
  local baseY=same_sheet and tonumber(reg:GetString('y','')) or nil
  if reg:GetString('has_samples','0')=='1' then baseX=nil;baseY=nil end
  local right=baseX and baseX+(tonumber(reg:GetString('width','0')) or 0)*scale or oldMaxX
  local dx=right+gap;local dy=baseY or oldMinY
  if math.abs(oldMaxX)<.001 then dx=(baseX or oldMinX)-gap-result.width*scale end
  if math.abs(oldMaxY)<.001 then dy=math.min(dy,-result.height*scale) end
  local width=job.Width+2*math.max(0,dx+result.width*scale-oldMaxX,oldMinX-dx)
  local height=job.Height+2*math.max(0,dy+result.height*scale-oldMaxY,oldMinY-dy)
  if width>job.Width+.001 or height>job.Height+.001 then
    job.SheetManager:ResizeSheet(job.SheetManager.ActiveSheetId,width,height,MaterialBlock().Thickness,false);job=VectricJob()
    if job.Width+.001<width or job.Height+.001<height then notify('Aspire не увеличил лист. Сборочный чертёж не добавлен.');return true end
    if dx+result.width*scale>job.MinX+job.Width+.001 and math.abs(job.MinX+job.Width-oldMaxX)<.001 then dx=job.MinX+gap end
    if dy+result.height*scale>job.MinY+job.Height+.001 and math.abs(job.MinY+job.Height-oldMaxY)<.001 then dy=job.MinY+gap end
  end
  if dx<job.MinX-.001 or dy<job.MinY-.001 or dx+result.width*scale>job.MinX+job.Width+.001 or dy+result.height*scale>job.MinY+job.Height+.001 then
    notify('Не удалось выделить место для сборочного чертежа на листе.');return true
  end
  local pending={}
  for _,outline in ipairs(result.info.contours) do
    local contour=Contour(0.0);contour:AppendPoint(Point2D(dx+outline.points[1][1]*scale,dy+outline.points[1][2]*scale))
    for i=2,#outline.points do contour:LineTo(Point2D(dx+outline.points[i][1]*scale,dy+outline.points[i][2]*scale)) end
    pending[#pending+1]=CreateCadContour(contour)
  end
  local layer=job.LayerManager:GetLayerWithName('INFO')
  layer.Name='INFO'
  set_machining_colour(layer,'INFO')
  for _,object in ipairs(pending) do layer:AddObject(object,true) end
  job:Refresh2DView()
  dialog:UpdateLabelField('status','Сборочный чертёж добавлен рядом с раскладкой на слой INFO. Детали не дублируются; INFO не фрезеровать.')
  return true
end

function OnLuaButton_FitCoupons(dialog)
  local o=read_fields(dialog);if not o then return true end
  o.task='fit_coupons'
  local result=calculate(o,nil,dialog);if not result then return true end
  if not result.coupon then notify('Движок не вернул пробники. Переустановите актуальный гаджет.');return true end
  -- Reserve space outside the old sheet in world coordinates, for any datum.
  local job=VectricJob();local scale=job.InMM and 1 or 1/25.4
  local w,h=result.width*scale,result.height*scale
  local oldx,oldy,oldright,oldtop=job.MinX,job.MinY,job.MinX+job.Width,job.MinY+job.Height
  local x=math.abs(oldright)<.001 and oldx-20*scale-w or oldright+20*scale
  local y=math.abs(oldtop)<.001 and -h or oldy
  local width=job.Width+2*math.max(0,x+w-oldright,oldx-x)
  local height=job.Height+2*math.max(0,y+h-oldtop,oldy-y)
  job.SheetManager:ResizeSheet(job.SheetManager.ActiveSheetId,width,height,MaterialBlock().Thickness,false)
  job=VectricJob()
  if x<job.MinX-.001 or y<job.MinY-.001 or x+w>job.MinX+job.Width+.001 or y+h>job.MinY+job.Height+.001 then
    notify('Aspire не выделил место для пробников. Векторы не добавлены.');return true
  end
  local dx,dy=(x-job.MinX)/scale,(y-job.MinY)/scale
  for _,part in ipairs(result.parts) do for _,c in ipairs(part.contours) do for _,point in ipairs(c.points) do point[1]=point[1]+dx;point[2]=point[2]+dy end end end
  if result.info then for _,c in ipairs(result.info.contours) do for _,point in ipairs(c.points) do point[1]=point[1]+dx;point[2]=point[2]+dy end end end
  result.width=job.Width/scale;result.height=job.Height/scale
  local success,created=pcall(add_vectors,result)
  if not success or not created then notify('Пробники не добавлены: '..tostring(created));return true end
  local reg=Registry('ShipoMasterCoupons_1')
  reg:SetString('sheet',active_sheet_key(VectricJob()))
  reg:SetString('signature',box_signature(o))
  reg:SetString('has_fit',result.coupon.has_fit and '1' or '0')
  reg:SetString('has_seam',result.coupon.has_seam and '1' or '0')
  for _,p in ipairs(result.coupon.presets) do
    reg:SetString('fit_'..p.index,tostring(p.fit));reg:SetString('seam_'..p.index,tostring(p.seam))
  end
  Registry('ShipoMasterAssembly_1'):SetString('has_samples','1')
  remember_passport(result,dialog)
  local values={}
  for _,p in ipairs(result.coupon.presets) do
    if result.coupon.has_fit or result.coupon.has_seam then values[#values+1]='V'..p.index..': '..(result.coupon.has_fit and ('соединения '..p.fit..' мм') or '')..(result.coupon.has_seam and ('; стык '..p.seam..' мм') or '') end
  end
  dialog:UpdateLabelField('coupon_status',table.concat(values,' · ')..' Создано '..#result.parts..' деталей рядом с прежним листом. После вырезания выберите лучшие варианты посадки. '..(result.coupon.has_bend and 'Пробник гиба — с внутренней стороной и исходной глубиной.' or 'Активного рисунка гиба нет.'))
  dialog:UpdateLabelField('status','Пробники добавлены отдельно. Основной комплект сохранён. INFO не фрезеровать.')
  return true
end
function OnLuaButton_ApplyCouponFit(dialog)
  local o=read_fields(dialog);if not o then return true end
  local reg=Registry('ShipoMasterCoupons_1')
  if reg:GetString('sheet','')~=active_sheet_key(VectricJob()) or reg:GetString('signature','')~=box_signature(o) then
    notify('Материал, фрезы или параметры изменились после создания пробников. Создайте новые пробники.');return true
  end
  local updates={}
  for _,item in ipairs({{'has_fit','CouponFitChoice','fit_','LockInterference'},{'has_seam','CouponSeamChoice','seam_','SeamInterference'}}) do
    if reg:GetString(item[1],'0')=='1' then
      local index=dialog:GetDropDownListValue(item[2]):match('([123])$')
      local value=index and reg:GetString(item[3]..index,'') or ''
      local number=tonumber(value)
      if not number or number<=0 or number>.5 then notify('Выберите один из трёх вариантов пробника.');return true end
      updates[#updates+1]={key=item[4],value=value,number=number}
    end
  end
  if #updates==0 then notify('Создан только пробник гиба. Параметры натяга не изменены.');return true end
  for _,item in ipairs(updates) do o[item.key]=item.number;dialog:UpdateTextField(item.key,item.value) end
  o.joint_locks=true;dialog:UpdateCheckBox('joint_locks',true)
  save_fields(o);reg:SetString('signature',box_signature(o))
  dialog:UpdateLabelField('coupon_status','Выбранные натяги подставлены, плотная посадка включена. Проверьте фрезы и пересоздайте весь комплект.')
  return true
end
function OnLuaButton_MouseRun(dialog)
  local action=dialog:GetTextField('MouseActionTicket')
  dialog:UpdateTextField('MouseActionTicket','')
  if action=='Create' then return OnLuaButton_Create(dialog) end
  if action=='CageCreate' then return OnLuaButton_CageCreate(dialog) end
  if action=='BoxAssembly' then return OnLuaButton_BoxAssembly(dialog) end
  if action=='FitCoupons' then return OnLuaButton_FitCoupons(dialog) end
  return true
end

function OnLuaButton_Create(dialog)
  local o = read_fields(dialog)
  if not o then return true end
  local result = calculate(o,nil,dialog)
  if not result then return true end
  local success,created,resized = pcall(add_vectors,result)
  if not success then notify('Ошибка добавления в Aspire: '..tostring(created));return true end
  if not created then return true end
  save_fields(o)
  remember_box_layout(result,o)
  remember_passport(result,dialog)
  local status=string.format('Готово: %d деталей. Раскладка %.1f × %.1f мм.',#result.parts,result.width,result.height)
  if resized then status=status..resized end
  if result.fit_note then status=status..' '..result.fit_note
  elseif result.joint_lock_count and result.joint_lock_count>0 then status=status..string.format(' Посадочные площадки: %d; натяг %.2f мм.',result.joint_lock_count,tonumber((tostring(o.LockInterference):gsub(',','.'))) or 0.1) end
  local bend=result.roof or result.round_box
  if result.round_box and result.round_box.seam and result.round_box.seam.kind=='puzzle_joint_no_glue' then
    local seam=result.round_box.seam
    status=status..string.format(' Стык без клея: %d замков, глубина зацепления %.2f мм. Сборка со смещением по толщине, затем дно и крышка в закрытые пазы.',seam.count,seam.depth)
  end
  if bend and bend.kerf then
    local c=bend.kerf
    if c.seam_cut_count and c.seam_cut_count>0 then
      status=status..string.format(' НЕСКВОЗНО с внутренней стороны: глубина %.3f мм, остаток %.3f мм; %d основных проходов, %d дополнительных у стыка; шаг %.3f мм.',c.depth,c.remaining,c.main_cut_count,c.seam_cut_count,c.pitch)
    else
    status=status..string.format(' НЕСКВОЗНО с внутренней стороны: глубина %.3f мм, остаток %.3f мм; %d пропилов, шаг %.3f мм.',c.depth,c.remaining,c.count,c.pitch)
    end
  end
  if result.info then status=status..' Номера деталей: слой INFO (не фрезеровать).' end
  if result.roof then status=status..string.format(' Крышка: %.1f × %.1f мм; подъём %.1f мм.',result.roof.panel_length,result.roof.developed_length,result.roof.rise) end
  dialog:UpdateLabelField('status',status)
  return true
end

local function read_cage(dialog)
  local o={task='cage'}
  for k,_ in pairs(cage_defaults) do o[k]=dialog:GetTextField(k) end
  local thickness=project_thickness()
  if not thickness then return nil end
  o.CagePanelT=thickness;o.CageTrayT=thickness
  dialog:UpdateTextField('CagePanelT',tostring(thickness))
  dialog:UpdateTextField('CageTrayT',tostring(thickness))
  o.cage_self_tap=dialog:GetCheckBox('cage_self_tap')
  o.cage_pdf_only=dialog:GetCheckBox('cage_pdf_only')
  return o
end
local function save_cage(o)
  local reg=Registry('ShipoMasterCage_1')
  for k,_ in pairs(cage_defaults) do
    if k~='CagePanelT' and k~='CageTrayT' then reg:SetString(k,tostring(o[k])) end
  end
  reg:SetBool('cage_self_tap',o.cage_self_tap)
  reg:SetBool('cage_pdf_only',o.cage_pdf_only)
end
function OnLuaButton_SaveSettings(dialog)
  -- Save UI values without running geometry, changing joint counts or validating a job.
  save_fields(field_values(dialog))
  local o={}
  for k,_ in pairs(cage_defaults) do o[k]=dialog:GetTextField(k) end
  o.cage_self_tap=dialog:GetCheckBox('cage_self_tap')
  o.cage_pdf_only=dialog:GetCheckBox('cage_pdf_only')
  save_cage(o)
  Registry('ShipoMasterCage_1'):SetString('cage_export_dir',dialog:GetTextField('cage_export_dir'))
  local led_reg=Registry('ShipoMasterLED_1')
  for k,v in pairs({LedLength='1000',LedCutStep='0',LedGap='0',LedOffset='0',LedThickness='',LedLine='0',LedWidth=''}) do led_reg:SetString(k,dialog:GetTextField(k) or v) end
  led_reg:SetBool('LedMidline',dialog:GetCheckBox('LedMidline'))
  settings_saved=true
  return true
end
function OnLuaButton_CageCreate(dialog)
  local o=read_cage(dialog)
  if not o then return true end
  local result=calculate(o,nil,nil)
  if not result then return true end
  local success,created,resized=pcall(add_vectors,result)
  if not success then notify('Ошибка добавления клетки: '..tostring(created));return true end
  if not created then return true end
  save_cage(o)
  local status=string.format('Готово: %d листовых деталей; %d труб. Чистый расход профиля %.1f мм.',#result.parts,#result.cage.members,result.cage.net_tube_length)..(resized or '')..' Подписи: слой INFO (не фрезеровать).'
  dialog:UpdateLabelField('cage_status',status)
  dialog:UpdateLabelField('status',status)
  return true
end
function OnLuaButton_CageExport(dialog)
  local folder=dialog:GetTextField('cage_export_dir')
  if not folder or folder:match('^%s*$') then notify('Выберите папку для чертежей клетки.');return true end
  local o=read_cage(dialog)
  if not o then return true end
  o.cage_export_dir=folder
  local result=calculate(o,nil,nil)
  if not result then return true end
  save_cage(o)
  dialog:UpdateLabelField('cage_status','Чертежи сохранены: '..(result.pdf_path or result.export_path))
  dialog:UpdateLabelField('status','Чертежи клетки сохранены: '..(result.pdf_path or result.export_path))
  return true
end

local function cleanup_update()
  if not update_pending then return end
  for _,name in ipairs({update_pending.request,update_pending.output,update_pending.output:gsub('%.lua$','.json'),update_pending.output:gsub('%.lua$','.log'),update_pending.launcher}) do os.remove(name) end
  update_pending=nil
end
local function update_launcher_text(text)
  -- Windows Script Host reads UTF-16 scripts reliably, including paths
  -- with Cyrillic characters and supplementary Unicode code points.
  local bytes={'\255\254'};local i=1
  local function unit(n) bytes[#bytes+1]=string.char(n%256,math.floor(n/256)) end
  while i<=#text do
    local first=text:byte(i);local size=first<128 and 1 or first<224 and 2 or first<240 and 3 or 4
    local cp=first%(size==1 and 128 or size==2 and 32 or size==3 and 16 or 8)
    for j=1,size-1 do cp=cp*64+text:byte(i+j)%64 end
    if cp<65536 then unit(cp) else cp=cp-65536;unit(55296+math.floor(cp/1024));unit(56320+cp%1024) end
    i=i+size
  end
  return table.concat(bytes)
end
function OnLuaButton_CheckKerfTool(dialog)
  local o=read_fields(dialog)
  if not o then return true end
  local result=calculate(o,nil,dialog,true)
  if result then
    dialog:UpdateLabelField('kerf_tool_hint',(result.profile_selection_message and result.profile_selection_message..'\n' or '')..'Проверка обработки пройдена без создания деталей. Плотность посадки задаётся прибавкой и натягом.')
  end
  return true
end
function OnLuaButton_CheckUpdate(dialog)
  if update_pending then return true end
  local request=os.tmpname();local output=request..'.lua';local launcher=request..'.vbs'
  local file=io.open(request,'w')
  if not file then
    dialog:UpdateTextField('update_check_state','error')
    dialog:UpdateLabelField('about_update_status','Не удалось начать проверку. Нажмите «Проверить сейчас» ещё раз.')
    return true
  end
  file:write('task=update_check\n');file:close()
  update_pending={request=request,output=output,launcher=launcher,started=os.time()}
  local command='"'..script_dir..'\\__runtime\\ShipoMasterEngine.exe" "'..request..'" "'..output..'"'
  file=io.open(launcher,'wb')
  if not file then
    cleanup_update();dialog:UpdateTextField('update_check_state','error')
    dialog:UpdateLabelField('about_update_status','Не удалось запустить фоновую проверку. Нажмите «Проверить сейчас» ещё раз.');return true
  end
  -- WScript only launches the windowless worker and exits; it never waits
  -- for the network request. All parameters are quoted file paths.
  file:write(update_launcher_text('CreateObject("WScript.Shell").Run "'..command:gsub('"','""')..'", 0, False\r\n'));file:close()
  dialog:UpdateTextField('update_check_state','pending')
  dialog:UpdateTextField('update_available','0')
  local launched,launch_kind,launch_code=os.execute('wscript.exe //B //Nologo "'..launcher..'"')
  os.remove(launcher)
  if launched==false or type(launched)=='number' and launched~=0 or launch_code and launch_code~=0 then
    cleanup_update();dialog:UpdateTextField('update_check_state','error')
    dialog:UpdateLabelField('about_update_status','Не удалось запустить фоновую проверку. Нажмите «Проверить сейчас» ещё раз.')
  end
  return true
end
function OnLuaButton_PollUpdateCheck(dialog)
  if not update_pending then return true end
  local loader=loadfile(update_pending.output)
  if loader then
    local success,result=pcall(loader)
    if success and type(result)=='table' and result.ok and type(result.message)=='string' then
      dialog:UpdateLabelField('about_update_status',result.message)
      dialog:UpdateTextField('update_available',result.available and '1' or '0')
      dialog:UpdateTextField('update_check_state','done')
      cleanup_update();return true
    end
  end
  if os.time()-update_pending.started>=45 then
    cleanup_update()
    dialog:UpdateTextField('update_check_state','error')
    dialog:UpdateLabelField('about_update_status','Не удалось проверить обновления. Проверьте Интернет и нажмите «Проверить сейчас».')
  end
  return true
end
function OnLuaButton_InstallUpdate(dialog)
  local result=calculate({task='update_download'},nil,nil)
  if result then
    dialog:UpdateLabelField('about_update_status',result.message)
    dialog:UpdateTextField('update_available','0')
  end
  return true
end

function OnLuaButton_Export(dialog)
  notify('Экспорт DXF временно отключён. Используйте «Создать в Aspire».')
  return true
end

function main(path)
  auto_profile_tool=nil;auto_profile_holder=nil
  last_joint_signature=nil
  notice_dialog=nil
  cleanup_update()
  tool_picker_ready=false
  script_dir = path
  if GetAppVersion() < 12 then notify('Для этой версии гаджета нужен Aspire 12 или новее.');return false end
  local thickness = project_thickness()
  if not thickness then return false end
  local reg = Registry('ShipoMasterAspire_1')
  if not reg:GetBool('UserCutterSet_2_3_4_6',false) then
    reg:SetString('dFreza','4')
    reg:SetBool('UserCutterSet_2_3_4_6',true)
  end
  local dialog = HTML_Dialog(false,'file:'..path..'\\ShipoMaster_Aspire.html',900,790,TITLE)
  dialog:AddTextField('MouseActionTicket','')
  dialog:AddLabelField('dialog_notice','')
  dialog:AddTextField('dialog_notice_sequence','0')
  local first_material=reg:GetString('material_kind','')==''
  for k,v in pairs(number_defaults) do
    local value = k == 'dMaterial' and thickness or reg:GetString(k,k=='SeamInterference' and reg:GetString('LockInterference',tostring(v)) or tostring(v))
    if (k=='SeamInterference' or k=='LockInterference') and first_material then value='0.03' end
    if (k == 'DMaterialDna' and reg:GetBool('bottom_same',true)) or
       (k == 'TolshinaPeregorodok' and reg:GetBool('divider_same',true)) or
       (k == 'RoofThickness' and reg:GetBool('roof_same',true)) then value = thickness end
    dialog:AddTextField(k,tostring(value))
  end
  for k,v in pairs(bool_defaults) do dialog:AddCheckBox(k,(k=='auto_joints' or k=='kerf_auto_tolerance') or reg:GetBool(k,v)) end
  for _,role in ipairs({'profile','kerf'}) do
    local picker=role=='profile' and 'ProfileToolPicker' or 'KerfToolPicker'
    local label=role=='profile' and 'ProfileToolName' or 'KerfToolName'
    dialog:AddLabelField(label,'Не выбран из Tool Database')
    local id=reg:GetBool(role..'_db',false) and ToolDBId('ShipoMasterAspire_1',role..'_tool_') or ToolDBId()
    dialog:AddToolPicker(picker,label,id)
    dialog:AddToolPickerValidToolType(picker,Tool.END_MILL)
    if role=='kerf' then dialog:AddToolPickerValidToolType(picker,Tool.BALL_NOSE) end
  end
  dialog:AddDropDownList('MaterialProfile',reg:GetString('material_kind','0')=='1' and 'Фанера' or 'Монолитный поликарбонат')
  dialog:AddDropDownListValue('MaterialProfile','Монолитный поликарбонат')
  dialog:AddDropDownListValue('MaterialProfile','Фанера')
  local m = math.max(0,math.min(#modes-1,reg:GetInt('mode',2)))
  dialog:AddDropDownList('mode',modes[m+1])
  for _,value in ipairs(modes) do dialog:AddDropDownListValue('mode',value) end
  local j = math.max(0,math.min(1,reg:GetInt('count_mode',0)))
  dialog:AddDropDownList('count_mode',joints[j+1])
  for _,value in ipairs(joints) do dialog:AddDropDownListValue('count_mode',value) end
  local old_mount=reg:GetInt('roof_mount',0)
  local rm = math.max(0,math.min(1,old_mount))
  if old_mount==2 then rm=0 end
  local cut=tonumber(reg:GetString('roof_cut_type','-1')) or -1
  if cut<0 then cut=old_mount==2 and 2 or reg:GetBool('roof_hinge',true) and 1 or 0 end
  dialog:UpdateTextField('roof_cut_type',tostring(math.max(0,math.min(2,cut))))
  dialog:AddDropDownList('roof_mount',roof_mounts[rm+1])
  for _,value in ipairs(roof_mounts) do dialog:AddDropDownListValue('roof_mount',value) end
  local led_reg=Registry('ShipoMasterLED_1')
  for k,v in pairs({LedLength='1000',LedCutStep='0',LedGap='0',LedOffset='0',LedThickness='',LedLine='0',LedWidth=''}) do dialog:AddTextField(k,led_reg:GetString(k,v)) end
  dialog:AddTextField('LedBoxWidth','')
  dialog:AddTextField('LedBoxLength','')
  dialog:AddCheckBox('LedMidline',led_reg:GetBool('LedMidline',true))
  local cage_reg=Registry('ShipoMasterCage_1')
  for k,v in pairs(cage_defaults) do dialog:AddTextField(k,(k=='CagePanelT' or k=='CageTrayT') and tostring(thickness) or cage_reg:GetString(k,tostring(v))) end
  dialog:AddCheckBox('cage_self_tap',cage_reg:GetBool('cage_self_tap',false))
  dialog:AddCheckBox('cage_pdf_only',cage_reg:GetBool('cage_pdf_only',true))
  dialog:AddTextField('cage_export_dir',cage_reg:GetString('cage_export_dir',''))
  dialog:AddDirectoryPicker('ChooseCageExport','cage_export_dir',true)
  dialog:AddLabelField('cage_status','Задайте параметры клетки. Крепление: наружные плоские угловые накладки.')
  dialog:AddTextField('update_available','0')
  dialog:AddTextField('update_check_state','idle')
  dialog:AddLabelField('about_update_status','Проверка обновлений начнётся в фоне после открытия окна.')
  for _,key in ipairs({'CouponFitChoice','CouponSeamChoice'}) do
    dialog:AddDropDownList(key,'Вариант 2')
    for i=1,3 do dialog:AddDropDownListValue(key,'Вариант '..i) end
  end
  dialog:AddLabelField('coupon_status','Пробники используют текущий материал и принятые фрезы. Натяги вокруг текущих значений.')
  local passport_reg=Registry('ShipoMasterPassport_1')
  dialog:AddTextField('passport_dir',passport_reg:GetString('folder',''))
  dialog:AddDirectoryPicker('ChoosePassport','passport_dir',true)
  dialog:AddLabelField('passport_status','Паспорт создаётся вместе с комплектом или пробниками.')
  dialog:AddTextField('export_dir','')
  dialog:AddDirectoryPicker('ChooseExport','export_dir',true)
  dialog:AddLabelField('status','Задайте размеры и нажмите «Создать в Aspire». Все размеры — в мм.')
  dialog:AddLabelField('joint_summary','Автоматический подбор учитывает толщину материала, фрезу и габариты.')
  dialog:AddLabelField('tool_status','')
  dialog:AddLabelField('kerf_tool_hint','Фрезы можно проверить и подобрать без создания деталей.')
  read_fields(dialog)
  settings_saved=false
  tool_picker_ready=true
  notice_dialog=dialog
  local accepted=dialog:ShowDialog()
  notice_dialog=nil
  cleanup_update()
  -- A Cancel/title-X may discard HTML values: preserve an already saved snapshot.
  if accepted or not settings_saved then OnLuaButton_SaveSettings(dialog) end
  return true
end
