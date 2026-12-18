extends Node2D
## ร่าง 2 มิติแบบขยับได้ (คล้าย VTuber) ประกอบจากชิ้นส่วนในโฟลเดอร์ pet/parts
## ทุกชิ้นเป็นรูปขนาดเท่ากัน (วาดเป็นเลเยอร์ใน Aseprite แล้วส่งออกทีละเลเยอร์) วางซ้อนกันตรงตำแหน่งเดิมเป๊ะ
## ขยับเอง: หายใจ กะพริบตา ปากขยับตามเสียง มองตามเมาส์ แกว่งแขนตอนเดิน และเปลี่ยนสีหน้าตามอารมณ์

const EMOTIONS := ["happy", "sad", "surprised", "thinking", "awkward", "angry", "sleepy"]
## ลำดับชั้น จากหลังสุดไปหน้าสุด
const LAYERS := ["back", "arm_back", "body", "arm_front", "head", "eyes", "mouth", "extra"]
## ชั้นที่ขยับไปพร้อมหัว (หายใจ / มองเมาส์)
const ON_HEAD := ["back", "head", "eyes", "mouth", "extra"]

var tex := {}  # ชื่อไฟล์ (ไม่มี .png) -> Texture2D
var spr := {}  # ชื่อชั้น -> Sprite2D
var base := {}  # ชื่อชั้น -> ตำแหน่งตั้งต้น
var px := 1.0  # 1 พิกเซลของรูป = กี่พิกเซลบนจอ
var unit := 1.0  # ขยับทีละกี่พิกเซลของรูป (ภาพพิกเซล = 1, รูปละเอียดอย่างแต้ม = มากกว่านั้น)
var smooth := false  # รูปละเอียด: หายใจแบบนุ่ม ไม่กระตุกทีละช่อง
var size := Vector2.ZERO  # ขนาดตัวบนจอ
var emotion := ""
var emotion_until := 0.0
var t := 0.0
var next_blink := 2.0
var blink_end := 0.0


## โหลดชิ้นส่วนจากโฟลเดอร์ คืน false ถ้าไม่มีชิ้นหลัก (body.png) = ใช้ตัวเดินแบบเดิม
func setup(dir: String, target_h: float) -> bool:
	for f in DirAccess.get_files_at(dir):
		if f.get_extension().to_lower() == "png":
			var img := Image.load_from_file(dir.path_join(f))
			if img:
				tex[f.get_basename()] = ImageTexture.create_from_image(img)
	if not tex.has("body"):
		return false
	var canvas := Vector2((tex["body"] as Texture2D).get_size())
	var pixel_art := canvas.y <= 160.0
	# ภาพพิกเซล: ขยายเป็นจำนวนเต็มเท่า จะได้คมไม่เบลอ · รูปละเอียด (แต้ม 18 ธ.ค.): ย่อขยายพอดีความสูงที่ขอ
	px = float(max(1, roundi(target_h / canvas.y))) if pixel_art else target_h / canvas.y
	if not pixel_art:
		unit = canvas.y / 120.0
		smooth = true
	size = canvas * px
	for layer in LAYERS:
		var key: String = layer
		if not tex.has(key) and layer != "eyes" and layer != "mouth" and layer != "extra":
			continue
		var s := Sprite2D.new()
		s.centered = false
		s.scale = Vector2(px, px)
		s.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST if pixel_art else CanvasItem.TEXTURE_FILTER_LINEAR
		var pivot := Vector2.ZERO
		if layer.begins_with("arm") and tex.has(key):
			pivot = _shoulder(tex[key])  # แขนหมุนรอบหัวไหล่ (หาเองจากรูป)
		s.offset = -pivot
		s.position = (pivot - canvas / 2.0) * px
		base[layer] = s.position
		if tex.has(key):
			s.texture = tex[key]
		spr[layer] = s
		add_child(s)
	return true


## หัวไหล่ = กลางขอบบนของส่วนที่มีสีในรูปแขน
func _shoulder(t2: Texture2D) -> Vector2:
	var r := t2.get_image().get_used_rect()
	return Vector2(r.position.x + r.size.x / 2.0, r.position.y + 1)


func has_part(part: String) -> bool:
	return tex.has(part)


## เปลี่ยนสีหน้า ("" = หน้าปกติ) seconds < 0 = ค้างไว้จนกว่าจะเปลี่ยนใหม่
func set_emotion(e: String, seconds := -1.0) -> void:
	emotion = e
	emotion_until = (t + seconds) if seconds > 0 else -1.0


## เรียกทุกเฟรม
## state: walk / idle / talk / held / fall   mouth_level: 0 ปิด 1 อ้านิดหน่อย 2 อ้ากว้าง
## look: ทิศที่ให้มอง (-1..1)   dir: 1 หันขวา, -1 หันซ้าย
func tick(d: float, state: String, mouth_level: int, look: Vector2, dir: int) -> void:
	t += d
	if emotion_until > 0.0 and t > emotion_until:
		emotion = ""
		emotion_until = -1.0
	var face := emotion
	if state == "held" or (state == "fall"):
		face = "surprised"  # ถูกหิ้ว / ตก = ตกใจ
	scale.x = -1.0 if dir < 0 else 1.0
	look.x *= scale.x  # กลับด้านตัวแล้ว ทิศมองก็ต้องกลับด้วย

	# --- หายใจ: หัวยุบลง 1 พิกเซลครึ่งจังหวะ (ง่วง = หายใจช้าและก้มหัว) ---
	var breath_len := 4.5 if face == "sleepy" else 3.2
	var head_dy := 1.0 if fmod(t, breath_len) > breath_len * 0.5 else 0.0
	if smooth:
		head_dy = 0.5 - 0.5 * cos(TAU * t / breath_len)
	if face == "sleepy":
		head_dy += 1.0
	# --- มองตามเมาส์: หัวเลื่อนตาม 1 พิกเซล ตาเลื่อนเพิ่มอีก 1 พิกเซล ---
	var head_look := Vector2(roundf(look.x * 0.8), 0.0)
	var eye_look := Vector2(roundf(look.x * 1.2), roundf(look.y * 1.2)).clamp(Vector2(-1, -1), Vector2(1, 1))
	if face == "thinking" or smooth:
		eye_look = Vector2.ZERO  # รูปละเอียด: ชั้นตารวมผม แว่น และมือไว้ด้วย ห้ามเลื่อนแยกจากหัว  # กำลังคิด: มองขึ้นข้างบนตามรูป ไม่มองเมาส์
	# --- เดิน: ตัวเด้งขึ้นลงตามจังหวะก้าว ---
	var hop := 0.0
	var swing := 0.0
	match state:
		"walk":
			var step := int(t * 6.0) % 2
			hop = -1.0 if step == 0 else 0.0
			swing = 14.0 if step == 0 else -14.0
		"held":
			swing = 50.0 + sin(t * 18.0) * 15.0  # ดิ้นแขนตอนถูกหิ้ว
		"talk":
			swing = sin(t * 4.0) * 8.0 if mouth_level > 0 else 0.0  # ทำท่าประกอบตอนพูด
	for layer in spr:
		var s: Sprite2D = spr[layer]
		var p: Vector2 = base[layer] + Vector2(0, hop * unit * px)  # เด้งทั้งตัว (ไม่ยุ่งกับตำแหน่งของร่างในหน้าต่าง)
		if layer in ON_HEAD:
			p += (Vector2(0, head_dy) + head_look) * unit * px
		if layer == "eyes":
			p += eye_look * px
		s.position = p
	if spr.has("arm_front"):
		spr["arm_front"].rotation_degrees = -swing
	if spr.has("arm_back"):
		spr["arm_back"].rotation_degrees = swing

	# --- กะพริบตา: ทุก 2-6 วินาที ---
	if t > next_blink:
		blink_end = t + 0.13
		next_blink = t + randf_range(2.0, 6.0)
	var eyes_key := "eyes"
	if t < blink_end and face != "happy" and face != "awkward" and tex.has("eyes_blink"):
		eyes_key = "eyes_blink"
	elif face != "" and tex.has("eyes_" + face):
		eyes_key = "eyes_" + face
	_show("eyes", eyes_key)

	# --- ปาก: พูดอยู่ = ขยับตามเสียง, ไม่ได้พูด = ตามอารมณ์ ---
	var mouth_key := "mouth"
	if mouth_level >= 2 or (mouth_level == 1 and not tex.has("mouth_half")):
		mouth_key = "mouth_open"
	elif mouth_level == 1:
		mouth_key = "mouth_half"
	elif face != "" and tex.has("mouth_" + face):
		mouth_key = "mouth_" + face
	_show("mouth", mouth_key)
	_show("extra", "extra_" + face if face != "" else "")


func _show(layer: String, key: String) -> void:
	if not spr.has(layer):
		return
	var s: Sprite2D = spr[layer]
	if key != "" and tex.has(key):
		s.texture = tex[key]
		s.visible = true
	else:
		s.visible = false


## รูปไอคอนในถาดไอคอน: ประกอบตัว + หัว + หน้าปกติ
func icon_image() -> Image:
	var body: Image = (tex["body"] as Texture2D).get_image()
	var img := Image.create(body.get_width(), body.get_height(), false, Image.FORMAT_RGBA8)
	for k in ["back", "arm_back", "body", "arm_front", "head", "eyes", "mouth"]:
		if tex.has(k):
			var part: Image = (tex[k] as Texture2D).get_image()
			part.convert(Image.FORMAT_RGBA8)
			img.blend_rect(part, Rect2i(Vector2i.ZERO, part.get_size()), Vector2i.ZERO)
	return img
