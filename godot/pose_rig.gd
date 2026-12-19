extends Node2D
## ร่างแต้ม 8 ท่า (Codex วาดใน drafts/taem-poses.html, Claude ตัดเป็นชั้นด้วย tools/make_taem_poses.py 18 ธ.ค.)
## แต่ละอารมณ์เป็น "ท่า" ของตัวเอง (ท่ามือ เอียงหัว ของประกอบ) วางซ้อน 4 ชั้นจากหลังไปหน้า:
##   under (ตัว หัว ตาขาว) → pupils (ตาดำ เลือกรูปตามทิศที่มองเมาส์) → over (เปลือกตา คิ้ว แว่น ผม แขน) → mouth
## ใช้ร่วมกับ main.gd แบบเดียวกับ rig.gd: setup / tick / set_emotion / emotion / icon_image

## อารมณ์ของเดแม็ก → ชื่อท่าในไฟล์
const POSE := {"": "normal", "happy": "happy", "thinking": "think", "surprised": "wow",
	"angry": "pout", "awkward": "shy", "sad": "sad", "sleepy": "sleep"}
const LAYERS := ["under", "pupils", "over", "mouth"]

var tex := {}  # ชื่อไฟล์ (ไม่มี .png) -> Texture2D
var spr := {}  # ชื่อชั้น -> Sprite2D
var px := 1.0
var size := Vector2.ZERO
var emotion := ""
var emotion_until := 0.0
var t := 0.0
var next_blink := 2.0
var blink_end := 0.0
var gaze := Vector2.ZERO  # มองค่อย ๆ เลื่อนตามเมาส์ ไม่กระตุก


## โหลดรูปท่าทั้งหมด คืน false ถ้าไม่มีท่าปกติ
func setup(dir: String, target_h: float) -> bool:
	for f in DirAccess.get_files_at(dir):
		if f.get_extension().to_lower() == "png":
			var img := Image.load_from_file(dir.path_join(f))
			if img:
				tex[f.get_basename()] = ImageTexture.create_from_image(img)
	if not tex.has("normal_under"):
		return false
	var canvas := Vector2((tex["normal_under"] as Texture2D).get_size())
	px = target_h / canvas.y
	size = canvas * px
	for layer in LAYERS:
		var s := Sprite2D.new()
		s.centered = true
		s.scale = Vector2(px, px)
		s.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
		spr[layer] = s
		add_child(s)
	return true


func has_part(part: String) -> bool:
	return tex.has(part)


## เปลี่ยนสีหน้า ("" = ปกติ) seconds < 0 = ค้างไว้จนกว่าจะเปลี่ยนใหม่
func set_emotion(e: String, seconds := -1.0) -> void:
	emotion = e
	emotion_until = (t + seconds) if seconds > 0 else -1.0


## เรียกทุกเฟรม · state: walk / idle / talk / held / fall · mouth_level: 0 ปิด 1 อ้านิด 2 อ้ากว้าง
## look: ทิศที่เมาส์อยู่ (-1..1) · dir: 1 หันขวา -1 หันซ้าย
func tick(d: float, state: String, mouth_level: int, look: Vector2, dir: int) -> void:
	t += d
	if emotion_until > 0.0 and t > emotion_until:
		emotion = ""
		emotion_until = -1.0
	var face := emotion
	if state == "held" or state == "fall":
		face = "surprised"  # ถูกหิ้ว / ตก = ตกใจ
	var pose: String = POSE.get(face, "normal")
	if not tex.has(pose + "_under"):
		pose = "normal"
	scale.x = -1.0 if dir < 0 else 1.0
	look.x *= scale.x

	# --- หายใจ (นุ่ม ๆ) และเด้งตอนเดิน ---
	var breath := 0.5 - 0.5 * cos(TAU * t / (4.5 if pose == "sleep" else 3.2))
	var hop := -3.0 if state == "walk" and int(t * 6.0) % 2 == 0 else 0.0
	for layer in spr:
		spr[layer].position = Vector2(0, (breath * 3.0 + hop) * px * 2.0)

	# --- มองตามเมาส์: ค่อย ๆ เลื่อน แล้วเลือกรูปตาดำที่ใกล้ที่สุด (9 ทิศ) ---
	gaze = gaze.lerp(look.clamp(Vector2(-1, -1), Vector2(1, 1)), minf(1.0, d * 6.0))
	var gx := clampi(roundi(gaze.x * 1.4), -1, 1)
	var gy := clampi(roundi(gaze.y * 1.4), -1, 1)

	# --- กะพริบตาทุก 2-6 วินาที (ท่าที่หลับตาอยู่แล้วไม่ต้อง) ---
	if t > next_blink:
		blink_end = t + 0.13
		next_blink = t + randf_range(2.0, 6.0)
	var blinking := t < blink_end and tex.has(pose + "_under_blink")
	_show("under", pose + ("_under_blink" if blinking else "_under"))
	_show("over", pose + ("_over_blink" if blinking else "_over"))
	_show("pupils", "" if blinking else "%s_pupils_%d_%d" % [pose, gx, gy])

	# --- ปาก: พูดอยู่ = ขยับตามเสียง ---
	var mouth := pose + "_mouth"
	if mouth_level >= 2:
		mouth = pose + "_mouth_open"
	elif mouth_level == 1:
		mouth = pose + "_mouth_half"
	_show("mouth", mouth)


func _show(layer: String, key: String) -> void:
	var s: Sprite2D = spr[layer]
	if key != "" and tex.has(key):
		s.texture = tex[key]
		s.visible = true
	else:
		s.visible = false


## รูปไอคอนในถาดไอคอน: ท่าปกติมองตรง
func icon_image() -> Image:
	var base: Image = (tex["normal_under"] as Texture2D).get_image()
	var img := Image.create(base.get_width(), base.get_height(), false, Image.FORMAT_RGBA8)
	for k in ["normal_under", "normal_pupils_0_0", "normal_over", "normal_mouth"]:
		if tex.has(k):
			var part: Image = (tex[k] as Texture2D).get_image()
			part.convert(Image.FORMAT_RGBA8)
			img.blend_rect(part, Rect2i(Vector2i.ZERO, part.get_size()), Vector2i.ZERO)
	return img
