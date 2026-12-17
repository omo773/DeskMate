extends Node2D
## ร่าง Live2D (แบบ VTuber ที่สตรีมเมอร์ใช้) ผ่านปลั๊กอิน GDCubism
## ใช้ระบบเดียวกับร่างชิ้นส่วน (rig.gd): สีหน้าตามอารมณ์ ปากตามเสียง มองตามเมาส์ กะพริบตา หายใจ
## สั่งโมเดลผ่าน "พารามิเตอร์มาตรฐาน" ของ Live2D เช่น ParamMouthOpenY = ปากอ้า
## โมเดลส่วนใหญ่ใช้ชื่อเดียวกัน ตัวไหนไม่มีพารามิเตอร์ไหน ก็แค่ข้ามไป
## ใช้ได้เฉพาะเมื่อมีปลั๊กอิน (godot/addons/gd_cubism) + ไฟล์ Live2DCubismCore.dll + โมเดลใน pet/live2d

const PRIORITY_IDLE := 1

## สีหน้า: ค่าที่อยากให้พารามิเตอร์เป็น (ไม่มีในตาราง = ค่าปกติของโมเดล)
## eye_open = ตาเปิดกี่ส่วน, mouth_open = ปากอ้าตอนไม่ได้พูด, look_lock = ไม่มองเมาส์
const FACES := {
	"happy": {"ParamMouthForm": 1.0, "ParamEyeLSmile": 1.0, "ParamEyeRSmile": 1.0, "ParamCheek": 1.0,
		"ParamBrowLY": 0.4, "ParamBrowRY": 0.4, "eye_open": 0.7},
	"sad": {"ParamMouthForm": -1.0, "ParamBrowLY": -0.5, "ParamBrowRY": -0.5, "ParamBrowLAngle": 0.6,
		"ParamBrowRAngle": 0.6, "eye_open": 0.7, "ParamAngleY": -8.0},
	"surprised": {"ParamMouthForm": -0.3, "ParamBrowLY": 1.0, "ParamBrowRY": 1.0, "eye_open": 1.3,
		"mouth_open": 0.45},
	"thinking": {"ParamMouthForm": -0.3, "ParamBrowLY": 0.3, "ParamBrowRY": -0.2, "ParamAngleZ": 10.0,
		"ParamAngleY": 6.0, "ParamEyeBallX": -0.6, "ParamEyeBallY": 0.7, "look_lock": 1.0},
	"awkward": {"ParamMouthForm": 0.3, "ParamCheek": 0.6, "ParamBrowLY": -0.3, "ParamBrowRY": -0.3,
		"ParamAngleZ": -8.0, "eye_open": 0.85},
	"angry": {"ParamMouthForm": -1.0, "ParamBrowLForm": -1.0, "ParamBrowRForm": -1.0, "ParamBrowLAngle": -1.0,
		"ParamBrowRAngle": -1.0, "ParamBrowLY": -0.4, "ParamBrowRY": -0.4, "eye_open": 0.8},
	"sleepy": {"ParamBrowLY": -0.3, "ParamBrowRY": -0.3, "eye_open": 0.3, "ParamAngleY": -18.0,
		"ParamAngleZ": 8.0, "mouth_open": 0.1},
}
## พารามิเตอร์ที่ร่างนี้คุมเองทุกเฟรม (ที่เหลือปล่อยให้ท่าขยับของโมเดลคุม เช่น แขน ผม)
const CONTROLLED := ["ParamAngleX", "ParamAngleY", "ParamAngleZ", "ParamBodyAngleX", "ParamBodyAngleZ",
	"ParamEyeBallX", "ParamEyeBallY", "ParamEyeLOpen", "ParamEyeROpen", "ParamEyeLSmile", "ParamEyeRSmile",
	"ParamMouthOpenY", "ParamMouthForm", "ParamBrowLY", "ParamBrowRY", "ParamBrowLForm", "ParamBrowRForm",
	"ParamBrowLAngle", "ParamBrowRAngle", "ParamCheek", "ParamBreath"]

var size := Vector2.ZERO  # ขนาดตัวบนจอ
var emotion := ""
var emotion_until := -1.0
var model = null  # GDCubismUserModel (มาจากปลั๊กอิน เลยไม่ระบุชนิดไว้ ร่างจะได้ไม่พังตอนไม่มีปลั๊กอิน)
var holder: Node2D = null  # ตัวจับโมเดล (ย่อขยาย + เลื่อนให้ตรงกลาง)
var params := {}  # ชื่อพารามิเตอร์ -> ตัวพารามิเตอร์ของโมเดล
var cur := {}  # ค่าตอนนี้ (ค่อย ๆ เลื่อนเข้าหาค่าเป้าหมาย ภาพจะได้นุ่ม)
var want := {}  # ค่าเป้าหมายของเฟรมนี้
var t := 0.0
var next_blink := 2.0
var blink_start := -1.0
var holder_base := Vector2.ZERO
var model_path := ""


## หาโมเดล (*.model3.json) ในโฟลเดอร์ แล้วโหลด คืน false ถ้าไม่มีปลั๊กอินหรือไม่มีโมเดล
func setup(dir: String, target_h: float) -> bool:
	if not ClassDB.class_exists("GDCubismUserModel"):
		return false
	model_path = _find_model(dir, 4)
	if model_path == "":
		return false
	model = ClassDB.instantiate("GDCubismUserModel")
	model.assets = model_path
	var info: Dictionary = model.get_canvas_info()
	if info.is_empty():
		push_warning("[demak] โหลดโมเดล Live2D ไม่ได้: " + model_path)
		model.free()
		model = null
		return false
	var canvas: Vector2 = info["size_in_pixels"]
	var origin: Vector2 = info["origin_in_pixels"]
	var s := target_h / canvas.y
	size = canvas * s
	# จุดกลางของตัวโมเดล = จุดกลางของร่างนี้ (โปรแกรมหลักจะได้วางตำแหน่งเหมือนร่างแบบอื่น)
	holder = Node2D.new()
	holder.scale = Vector2(s, s)
	holder_base = -(canvas / 2.0 - origin) * s
	holder.position = holder_base
	holder.add_child(model)
	add_child(holder)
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
	for k in f:
		if String(k).begins_with("Param"):
			want[k] = f[k]

	# --- มองตามเมาส์ + โยกหัวเบา ๆ เหมือนมีชีวิต ---
	var sway := Vector2(sin(t * 0.7) * 3.0, sin(t * 0.9 + 1.0) * 2.0)
	var head := Vector2(look.x * 25.0, -look.y * 20.0) + sway
	if f.has("look_lock"):
		head = sway
	else:
		want["ParamEyeBallX"] = clampf(look.x * 1.3, -1.0, 1.0)
		want["ParamEyeBallY"] = clampf(-look.y * 1.3, -1.0, 1.0)
	if state == "walk":
		head.x += dir * 15.0  # เดินไปทางไหน หันไปทางนั้น
	if mouth_level > 0:
		head.y += mouth_level * 2.0  # พยักหน้านิด ๆ ตอนพูด
	want["ParamAngleX"] = head.x + f.get("ParamAngleX", 0.0)
	want["ParamAngleY"] = head.y + f.get("ParamAngleY", 0.0)
	want["ParamAngleZ"] = f.get("ParamAngleZ", 0.0) + sin(t * 0.5) * 2.0
	want["ParamBodyAngleX"] = look.x * 6.0
	want["ParamBodyAngleZ"] = sin(t * 12.0) * 8.0 if state == "held" else 0.0  # ดิ้นตอนถูกหิ้ว

	# --- หายใจ ---
	var breath_len := 4.5 if face == "sleepy" else 3.2
	want["ParamBreath"] = 0.5 + 0.5 * sin(t * TAU / breath_len)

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
	want["ParamMouthOpenY"] = [0.0, 0.45, 1.0][clampi(mouth_level, 0, 2)] if mouth_level > 0 else f.get("mouth_open", 0.0)

	# --- เดิน: ตัวเด้งขึ้นลงตามจังหวะก้าว ---
	var hop := -3.0 if state == "walk" and int(t * 6.0) % 2 == 0 else 0.0
	holder.position = holder_base + Vector2(0, hop)

	# ค่อย ๆ เลื่อนค่าเข้าหาเป้าหมาย (ปากเร็ว หน้าช้า)
	for k in CONTROLLED + ["eye_open"]:
		var target: float = want.get(k, _neutral(k))
		var rate := 30.0 if k == "ParamMouthOpenY" else (40.0 if k == "eye_open" else 8.0)
		cur[k] = lerpf(cur.get(k, target), target, 1.0 - exp(-rate * d))


## ค่าปกติของพารามิเตอร์ (ตามที่คนทำโมเดลตั้งไว้)
func _neutral(k: String) -> float:
	if k == "eye_open":
		return 1.0
	if params.has(k):
		return params[k].default_value
	return 0.0


## ปลั๊กอินเรียกทุกเฟรม: เขียนค่าที่คำนวณไว้ลงโมเดล
func _on_cubism_process(m, _delta: float) -> void:
	if params.is_empty():
		for p in m.get_parameters():
			params[p.id] = p
	for k in CONTROLLED:
		if not params.has(k) or not cur.has(k):
			continue
		var p = params[k]
		var v: float = cur[k]
		if k == "ParamEyeLOpen" or k == "ParamEyeROpen":
			v = p.default_value * cur.get("eye_open", 1.0)
		p.value = clampf(v, p.minimum_value, p.maximum_value)


## รูปไอคอนในถาดไอคอน: ไม่มี (ใช้รูปเดแม็กตัวเดินแทน)
func icon_image() -> Image:
	return null
