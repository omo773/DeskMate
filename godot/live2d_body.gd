extends Node2D
## ร่าง Live2D (แบบ VTuber ที่สตรีมเมอร์ใช้) ผ่านปลั๊กอิน GDCubism
## ใช้ระบบเดียวกับร่างชิ้นส่วน (rig.gd): สีหน้าตามอารมณ์ ปากตามเสียง มองตามเมาส์ กะพริบตา หายใจ
## สั่งโมเดลผ่าน "พารามิเตอร์มาตรฐาน" ของ Live2D เช่น ParamAngleX = หันหน้า
## พารามิเตอร์ปากและตาอ่านจากไฟล์ .model3.json ของโมเดล (กลุ่ม LipSync / EyeBlink)
## ตัวไหนไม่มีพารามิเตอร์ไหน ก็แค่ข้ามไป
## ใช้ได้เฉพาะเมื่อมีปลั๊กอิน (godot/addons/gd_cubism) + ไฟล์ Live2DCubismCore.dll + โมเดลใน pet/live2d

const PRIORITY_IDLE := 1
const MASK_SIZE := 512  # วัดแล้ว: 512 = RAM ~250 MB, ลื่น 60 ภาพ/วินาที (ค่าเดิม 3.3 GB, 35 ภาพ/วินาที)

## สีหน้า (ไม่มีในตาราง = ค่าปกติของโมเดล)
##   Param...   : -1..1 เทียบกับช่วงค่าของโมเดล (0 = ค่าปกติ, 1 = สุดทางบวก, -1 = สุดทางลบ)
##   angle_y/z  : หันหน้าเพิ่ม (องศา)   eye_open: ตาเปิดกี่ส่วน   mouth_open: ปากอ้าตอนไม่ได้พูด
##   mouth_form : ยิ้ม (+) / บึ้ง (-)   mouth_angry: ปากโกรธ   look_lock: ไม่มองเมาส์ (มองตาม eye_x/eye_y)
const FACES := {
	"happy": {"mouth_form": 1.0, "ParamEyeLSmile": 1.0, "ParamEyeRSmile": 1.0, "ParamCheek": 1.0,
		"ParamBrowLY": 0.4, "ParamBrowRY": 0.4, "eye_open": 0.7},
	"sad": {"mouth_form": -1.0, "ParamBrowLY": -0.5, "ParamBrowRY": -0.5, "ParamBrowLAngle": 0.6,
		"ParamBrowRAngle": 0.6, "eye_open": 0.7, "angle_y": -8.0},
	"surprised": {"mouth_form": -0.3, "ParamBrowLY": 1.0, "ParamBrowRY": 1.0, "eye_open": 1.3,
		"mouth_open": 0.45},
	"thinking": {"mouth_form": -0.3, "ParamBrowLY": 0.3, "ParamBrowRY": -0.2, "angle_z": 10.0,
		"angle_y": 6.0, "eye_x": -0.6, "eye_y": 0.7, "look_lock": 1.0},
	"awkward": {"mouth_form": 0.3, "ParamCheek": 0.6, "ParamBrowLY": -0.3, "ParamBrowRY": -0.3,
		"angle_z": -8.0, "eye_open": 0.85},
	"angry": {"mouth_form": -1.0, "mouth_angry": 1.0, "ParamBrowLForm": -1.0, "ParamBrowRForm": -1.0,
		"ParamBrowLAngle": -1.0, "ParamBrowRAngle": -1.0, "ParamBrowLY": -0.4, "ParamBrowRY": -0.4, "eye_open": 0.8},
	"sleepy": {"ParamBrowLY": -0.3, "ParamBrowRY": -0.3, "eye_open": 0.3, "angle_y": -18.0,
		"angle_z": 8.0, "mouth_open": 0.1},
}
## พารามิเตอร์สีหน้าที่ปรับตามช่วงค่าของโมเดล
const NORM := ["ParamEyeLSmile", "ParamEyeRSmile", "ParamBrowLY", "ParamBrowRY", "ParamBrowLForm",
	"ParamBrowRForm", "ParamBrowLAngle", "ParamBrowRAngle", "ParamCheek"]
## ค่าที่ร่างนี้คำนวณเองทุกเฟรม (ค่อย ๆ เลื่อนเข้าหาเป้าหมาย ภาพจะได้นุ่ม)
const KEYS := ["angle_x", "angle_y", "angle_z", "body_x", "body_z", "eye_x", "eye_y", "breath",
	"eye_open", "mouth", "mouth_form", "mouth_angry"]

var size := Vector2.ZERO  # ขนาดตัวบนจอ
var emotion := ""
var emotion_until := -1.0
var model = null  # GDCubismUserModel (มาจากปลั๊กอิน เลยไม่ระบุชนิดไว้ ร่างจะได้ไม่พังตอนไม่มีปลั๊กอิน)
var holder: Node2D = null  # ตัวจับโมเดล (ย่อขยาย + เลื่อนให้ตรงกลาง)
var clip: Control = null  # กรอบตัดภาพ (โชว์แค่ครึ่งตัวบนแบบ VTuber)
var model_path := ""
var lip_ids: Array = ["ParamMouthOpenY"]  # พารามิเตอร์ปากอ้า (ขยับตามเสียง)
var blink_ids: Array = ["ParamEyeLOpen", "ParamEyeROpen"]  # พารามิเตอร์ลืมตา
var params := {}  # ชื่อพารามิเตอร์ -> ตัวพารามิเตอร์ของโมเดล
var cur := {}  # ค่าตอนนี้
var want := {}  # ค่าเป้าหมายของเฟรมนี้
var t := 0.0
var next_blink := 2.0
var blink_start := -1.0
var holder_base := Vector2.ZERO


## หาโมเดล (*.model3.json) ในโฟลเดอร์ แล้วโหลด คืน false ถ้าไม่มีปลั๊กอินหรือไม่มีโมเดล
## target_h = ความสูงบนจอ, crop = โชว์ส่วนบนของโมเดลกี่ส่วน (1 = ทั้งตัว, 0.5 = หัวถึงเอว)
func setup(dir: String, target_h: float, crop := 1.0) -> bool:
	if not ClassDB.class_exists("GDCubismUserModel"):
		return false
	model_path = _find_model(dir, 4)
	if model_path == "":
		return false
	_read_groups()
	model = ClassDB.instantiate("GDCubismUserModel")
	# ขนาดภาพที่ใช้ตัดขอบชิ้นส่วน (เช่น ตาไม่ล้นเบ้า) ปล่อยค่าเดิม = กิน RAM ถึง 3 GB (วัดกับเหมา)
	model.mask_viewport_size = MASK_SIZE
	model.assets = model_path
	var info: Dictionary = model.get_canvas_info()
	if info.is_empty():
		push_warning("[demak] โหลดโมเดล Live2D ไม่ได้: " + model_path)
		model.free()
		model = null
		return false
	var canvas: Vector2 = info["size_in_pixels"]
	var origin: Vector2 = info["origin_in_pixels"]
	crop = clampf(crop, 0.2, 1.0)
	var s := target_h / (canvas.y * crop)
	size = Vector2(canvas.x * s, target_h)
	# กรอบตัดภาพ: จุดกลางกรอบ = จุดกลางของร่างนี้ (โปรแกรมหลักจะได้วางตำแหน่งเหมือนร่างแบบอื่น)
	clip = Control.new()
	clip.clip_contents = true
	clip.mouse_filter = Control.MOUSE_FILTER_IGNORE
	clip.position = -size / 2.0
	clip.size = size
	holder = Node2D.new()
	holder.scale = Vector2(s, s)
	holder_base = origin * s  # จุดศูนย์กลางของโมเดล วัดจากมุมซ้ายบนของผืน
	holder.position = holder_base
	holder.add_child(model)
	clip.add_child(holder)
	add_child(clip)
	# ตัวคุมพารามิเตอร์: ปลั๊กอินจะเรียกทุกเฟรม หลังท่าขยับ ก่อนผมพลิ้ว
	var fx = ClassDB.instantiate("GDCubismEffectCustom")
	fx.connect("cubism_process", _on_cubism_process)
	model.add_child(fx)
	return true


func _find_model(dir: String, depth: int) -> String:
	if depth < 0 or not DirAccess.dir_exists_absolute(dir):
		return ""
	var files := DirAccess.get_files_at(dir)
	files.sort()
	for f in files:
		if f.ends_with(".model3.json"):
			return dir.path_join(f)
	var dirs := DirAccess.get_directories_at(dir)
	dirs.sort()
	for sub in dirs:
		var found := _find_model(dir.path_join(sub), depth - 1)
		if found != "":
			return found
	return ""


## อ่านจากไฟล์โมเดลว่าใช้พารามิเตอร์ไหนขยับปาก (LipSync) และกะพริบตา (EyeBlink)
func _read_groups() -> void:
	var cfg = JSON.parse_string(FileAccess.get_file_as_string(model_path))
	if typeof(cfg) != TYPE_DICTIONARY:
		return
	for g in cfg.get("Groups", []):
		if typeof(g) != TYPE_DICTIONARY or g.get("Ids", []).is_empty():
			continue
		if g.get("Name") == "LipSync":
			lip_ids = g["Ids"]
		elif g.get("Name") == "EyeBlink":
			blink_ids = g["Ids"]


func _ready() -> void:
	if model == null:
		return
	# ท่ายืนเฉย ๆ ของโมเดล (ถ้ามี) เล่นวนไปเรื่อย ๆ: ปกติจะชื่อกลุ่ม Idle
	var motions: Dictionary = model.get_motions()
	for group in motions:
		if String(group).to_lower() == "idle" and int(motions[group]) > 0:
			model.start_motion_loop(group, 0, PRIORITY_IDLE, true, true)
			break


func has_part(_part: String) -> bool:
	return false


## เปลี่ยนสีหน้า ("" = หน้าปกติ) seconds < 0 = ค้างไว้จนกว่าจะเปลี่ยนใหม่
func set_emotion(e: String, seconds := -1.0) -> void:
	emotion = e
	emotion_until = (t + seconds) if seconds > 0 else -1.0


## เรียกทุกเฟรมจากโปรแกรมหลัก (เหมือน rig.gd)
func tick(d: float, state: String, mouth_level: int, look: Vector2, dir: int) -> void:
	t += d
	if emotion_until > 0.0 and t > emotion_until:
		emotion = ""
		emotion_until = -1.0
	var face := emotion
	if state == "held" or state == "fall":
		face = "surprised"
	var f: Dictionary = FACES.get(face, {})
	want.clear()
	for k in NORM:
		want[k] = f.get(k, 0.0)

	# --- มองตามเมาส์ + โยกหัวเบา ๆ เหมือนมีชีวิต ---
	var sway := Vector2(sin(t * 0.7) * 3.0, sin(t * 0.9 + 1.0) * 2.0)
	var head := sway
	if f.has("look_lock"):
		want["eye_x"] = f.get("eye_x", 0.0)
		want["eye_y"] = f.get("eye_y", 0.0)
	else:
		head += Vector2(look.x * 25.0, -look.y * 20.0)
		want["eye_x"] = clampf(look.x * 1.3, -1.0, 1.0)
		want["eye_y"] = clampf(-look.y * 1.3, -1.0, 1.0)
	if state == "walk":
		head.x += dir * 15.0  # เดินไปทางไหน หันไปทางนั้น
	if mouth_level > 0:
		head.y += mouth_level * 2.0  # พยักหน้านิด ๆ ตอนพูด
	want["angle_x"] = head.x
	want["angle_y"] = head.y + f.get("angle_y", 0.0)
	want["angle_z"] = f.get("angle_z", 0.0) + sin(t * 0.5) * 2.0
	want["body_x"] = look.x * 6.0
	want["body_z"] = sin(t * 12.0) * 8.0 if state == "held" else 0.0  # ดิ้นตอนถูกหิ้ว

	# --- หายใจ ---
	var breath_len := 4.5 if face == "sleepy" else 3.2
	want["breath"] = 0.5 + 0.5 * sin(t * TAU / breath_len)

	# --- กะพริบตา: ทุก 2-6 วินาที ปิดแล้วเปิดใน 0.15 วินาที ---
	if t > next_blink:
		blink_start = t
		next_blink = t + randf_range(2.0, 6.0)
	var open: float = f.get("eye_open", 1.0)
	var bp := (t - blink_start) / 0.15
	if bp >= 0.0 and bp < 1.0 and face != "sleepy":
		open *= 1.0 - sin(bp * PI)
	want["eye_open"] = open

	# --- ปาก: พูดอยู่ = ขยับตามเสียง, ไม่ได้พูด = ตามอารมณ์ ---
	want["mouth"] = [0.0, 0.5, 1.0][clampi(mouth_level, 0, 2)] if mouth_level > 0 else f.get("mouth_open", 0.0)
	want["mouth_form"] = f.get("mouth_form", 0.0)
	want["mouth_angry"] = f.get("mouth_angry", 0.0)

	# --- เดิน: ตัวเด้งขึ้นลงตามจังหวะก้าว ---
	var hop := -3.0 if state == "walk" and int(t * 6.0) % 2 == 0 else 0.0
	holder.position = holder_base + Vector2(0, hop)

	# ค่อย ๆ เลื่อนค่าเข้าหาเป้าหมาย (ปากกับตาเร็ว หน้าช้า)
	for k in KEYS + NORM:
		var target: float = want.get(k, 0.0)
		var rate := 30.0 if k == "mouth" else (40.0 if k == "eye_open" else 8.0)
		cur[k] = lerpf(cur.get(k, target), target, 1.0 - exp(-rate * d))


## ปลั๊กอินเรียกทุกเฟรม: เขียนค่าที่คำนวณไว้ลงโมเดล
func _on_cubism_process(m, _delta: float) -> void:
	if params.is_empty():
		for p in m.get_parameters():
			params[p.id] = p
	if cur.is_empty():
		return
	_set_abs("ParamAngleX", cur["angle_x"])
	_set_abs("ParamAngleY", cur["angle_y"])
	_set_abs("ParamAngleZ", cur["angle_z"])
	_set_abs("ParamBodyAngleX", cur["body_x"])
	_set_abs("ParamBodyAngleZ", cur["body_z"])
	_set_abs("ParamEyeBallX", cur["eye_x"])
	_set_abs("ParamEyeBallY", cur["eye_y"])
	_set_abs("ParamBreath", cur["breath"])
	for k in NORM:
		_set_norm(k, cur[k])
	for k in blink_ids:
		if params.has(k):
			_set_abs(k, params[k].default_value * cur["eye_open"])
	for k in lip_ids:
		_set_norm(k, cur["mouth"])
	# ปากยิ้ม/บึ้ง: โมเดลมาตรฐานใช้ ParamMouthForm บางตัว (เช่น เหมา) แยกเป็นมุมปากขึ้น/ลง
	if params.has("ParamMouthForm"):
		_set_norm("ParamMouthForm", cur["mouth_form"])
	else:
		_set_norm("ParamMouthUp", maxf(cur["mouth_form"], 0.0))
		_set_norm("ParamMouthDown", maxf(-cur["mouth_form"], 0.0))
	_set_norm("ParamMouthAngry", cur["mouth_angry"])


func _set_abs(id: String, v: float) -> void:
	if params.has(id):
		var p = params[id]
		p.value = clampf(v, p.minimum_value, p.maximum_value)


## v = -1..1 : 0 = ค่าปกติของโมเดล, 1 = สุดทางบวก, -1 = สุดทางลบ
func _set_norm(id: String, v: float) -> void:
	if params.has(id):
		var p = params[id]
		var d: float = p.default_value
		p.value = d + (p.maximum_value - d) * v if v >= 0.0 else d + (d - p.minimum_value) * v


## ส่วนที่รับคลิก (วัดจากจุดกลางร่าง): เอาเฉพาะช่วงกลางที่มีตัวละคร ด้านข้างที่ว่างให้คลิกทะลุได้
func hit_rect() -> Rect2:
	return Rect2(-size.x * 0.3, -size.y / 2.0, size.x * 0.6, size.y)


## รูปไอคอนในถาดไอคอน: ไม่มี (ใช้รูปเดแม็กตัวเดินแทน)
func icon_image() -> Image:
	return null
