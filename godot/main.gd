extends Node2D
## เดแม็กใน Godot (ต้นแบบ)
## ร่างใหม่ของเดแม็ก: เดินบนจอ ลากไปวางตรงไหนก็ได้ (จำตำแหน่งไว้) คลิกเพื่อคุย คลิกขวาเพื่อเปิดเมนู
## สมอง ชิป และความจำ ยังมาจากแอปเดแม็กเหมือนเดิม (ต้องเปิดแอปเดแม็กไว้)
## รูปร่างใช้ไฟล์ในโฟลเดอร์ pet ของเดแม็ก (วาดใหม่ใน Aseprite ได้)

const W := 420  # ขนาดหน้าต่าง (ส่วนที่ว่างจะโปร่งใสและคลิกทะลุได้)
const H := 460  # สูงพอให้กรอบคำแปลเกมยาว ๆ
const SPEED := 70.0  # ความเร็วเดิน (พิกเซล/วินาที)
const GRAVITY := 2600.0
const FRAMES := ["stand", "blink", "walk1", "walk2", "talk"]
const PoseRigScript := preload("res://pose_rig.gd")  # ร่างแต้ม 8 ท่า (pet/taem)
const RigScript := preload("res://rig.gd")  # ร่าง 2 มิติขยับได้ (ชิ้นส่วนใน pet/parts)
const BODY_H := 120.0  # ความสูงของร่างขยับได้บนจอ (พิกเซล ก่อนคูณความละเอียดจอ)
const Live2DScript := preload("res://live2d_body.gd")  # ร่าง Live2D แบบ VTuber (โมเดลใน pet/live2d)
const LIVE2D_H := 330.0  # ความสูงของร่าง Live2D ในหน้าต่าง (พิกเซล)
const LIVE2D_CROP := 0.55  # โชว์ส่วนบนของโมเดลกี่ส่วน (1 = ทั้งตัว, 0.55 = หัวถึงเอว แบบ VTuber)
const SLEEP_AFTER := 180.0  # ไม่มีใครเล่นด้วยนานเท่านี้ (วินาที) = ง่วง
const EMOTION_WORDS := {
	"happy": ["😊", "😄", "😁", "😆", "🥰", "😍", "🤩", "🎉", "👍", "💪", "🔥", "✨", "🎮", "555", "ดีใจ", "เยี่ยม", "สุดยอด", "เก่งมาก"],
	"sad": ["😢", "😭", "😞", "😔", "🥺", "เสียใจ", "เศร้า"],
	"surprised": ["😮", "😲", "😱", "🤯", "ว้าว", "ตกใจ", "จริงเหรอ"],
	"thinking": ["🤔", "อืม"],
	"awkward": ["😅", "😓", "🙏", "ขอโทษ", "แหะ"],
	"angry": ["😠", "😡", "💢"],
	"sleepy": ["😴", "💤", "ง่วง", "ฝันดี", "ราตรีสวัสดิ์"],
}

var app_dir := ""
var tex := {}
var dpi := 1.0
var sprite: Node2D  # ตัวเดแม็ก: รูปพิกเซลแบบเดิม (Sprite2D) หรือร่างขยับได้ (rig)
var rig = null  # ร่างขยับได้ (rig.gd) ถ้ามีชิ้นส่วนใน pet/parts
var force_mouth := -1  # โหมดทดสอบ: บังคับท่าปาก
var spectrum: AudioEffectSpectrumAnalyzerInstance  # ฟังเสียงพูด เพื่อขยับปากตาม
var voice_peak := 0.02
var mouth_level := 0
var mouth_hold := 0.0
var flap_until := 0.0  # ไม่มีเสียง (ปิดเสียงไว้): ขยับปากถึงเวลานี้
var last_active := 0.0  # ครั้งล่าสุดที่มีคนเล่นด้วย (วินาที)
var test_mode := false  # โหมดทดสอบ: ไม่ยุ่งกับร่างจริงที่เปิดอยู่ (ไม่เขียนไฟล์ ไม่เปิดแอป)
var sprite_size := Vector2.ZERO
var bubble: PanelContainer
var bubble_label: Label
var input: LineEdit
var http: HTTPRequest
var voice_http: HTTPRequest
var events_http: HTTPRequest
var mini_http: HTTPRequest  # 💬 กล่องแชทข้างร่าง (หน้าต่างของแอปเดแม็ก)
var mini_open := false
var mini_last := Vector2.INF  # ตำแหน่งล่าสุดที่บอกกล่องแชทไป
var mini_toggling := false
var tray_menu: PopupMenu
var floor_y := 0.0  # ตำแหน่งหน้าต่างตอนยืน (ใช้เมื่อ has_floor = true)
var has_floor := false  # false = ยืนที่ขอบล่างจอ
var top_mode := false  # true = ตัวอยู่บนสุดของหน้าต่าง กรอบคำพูดอยู่ใต้ตัว (ใช้ตอนวางไว้ใกล้ขอบบนจอ)
var spacer: Control
var walk_enabled := true
var clock_always := true  # ⏱️ คลิกขวา → "แสดงเวลาตลอด" (ปิด = ป้ายโผล่เฉพาะตอนจับเวลาเรียน/พัก)
var voice_player: AudioStreamPlayer
var parts_http: HTTPRequest
var voice_parts := PackedStringArray()
var voice_next := 0
var voice_queue: Array[AudioStream] = []
var voice_live := ""  # พูดแบบสายพาน: เลขคำตอบที่กำลังพูด (ขอเสียงทีละท่อนจาก /speak_live)
var voice_live_done := false

var screen: Rect2i
var pos := Vector2.ZERO  # ตำแหน่งหน้าต่างบนจอ
var vel_y := 0.0
var dir := 1
var state := "walk"  # walk / idle / talk / held / fall
var timer := 4.0
var anim_t := 0.0
var talking := false
var bubble_hide_at := -1.0
# ⏱️ ป้ายเวลาเล็ก ๆ ข้างตัวแต้ม: ปกติบอกเวลาตอนนี้ ตอนจับเวลาเรียน (Pomodoro ในแอป) บอกเวลาที่เหลือ (19 ธ.ค.)
var clock_box: PanelContainer
var clock_label: Label
var study := {}
var study_pending := false
var study_last := 0
var study_deferred := ""
var clock_next := 0.0
var pressed := false
var moved := false
var drag_start := Vector2.ZERO
var drag_offset := Vector2.ZERO
var last_passthrough := Rect2()


func _ready() -> void:
	app_dir = ProjectSettings.globalize_path("res://").trim_suffix("/").get_base_dir()
	test_mode = DisplayServer.get_name() == "headless" or OS.get_environment("DEMAK_SNAPSHOT") != "" or OS.get_environment("DEMAK_TEST") != ""
	# บอกแอปเดแม็กว่าร่าง Godot ออกมาแล้ว (แอปจะได้ไม่เปิดร่างซ้ำ และเก็บร่างได้ด้วยปุ่ม 🤖)
	if not test_mode:
		var f := FileAccess.open(app_dir.path_join("godot/.pid"), FileAccess.WRITE)
		if f:
			f.store_string(str(OS.get_process_id()))
			f.close()
	var port := FileAccess.get_file_as_string(app_dir.path_join("demak_port.txt")).strip_edges()
	if test_mode:
		pass
	elif port == "":
		_wake_brain()  # เปิดร่างก่อน: ไปเปิดแอปเดแม็ก (สมอง) ให้เอง
	else:
		# มีไฟล์บอก port แต่อาจค้างจากครั้งก่อน (แอปถูกปิดกะทันหัน): ลองทักดูก่อน ไม่ตอบ = ไปปลุก
		var probe := HTTPRequest.new()
		probe.timeout = 3.0
		add_child(probe)
		probe.request_completed.connect(func(result, code, _h, _b):
			if result != HTTPRequest.RESULT_SUCCESS or code != 200:
				_wake_brain()
			probe.queue_free())
		probe.request("http://127.0.0.1:%s/voice" % port)

	var win := get_window()
	win.mode = Window.MODE_WINDOWED  # บางเครื่องเปิดมาแบบขยายเต็มจอ ต้องบังคับให้เป็นหน้าต่างขนาดปกติ
	win.transparent = true
	get_viewport().transparent_bg = true
	win.borderless = true
	win.always_on_top = true
	win.size = Vector2i(W, H)
	screen = DisplayServer.screen_get_usable_rect(win.current_screen)
	dpi = max(1.0, DisplayServer.screen_get_dpi(win.current_screen) / 96.0)

	_load_frames()
	_build_ui()
	_build_tray()

	pos = Vector2(screen.position.x + randi() % max(1, screen.size.x - W), screen.end.y - H)
	_load_place()
	if tray_menu:
		_paint_walk()
	say("สวัสดี! คลิกที่ตัวเพื่อคุย\nลากไปวางตรงไหนก็ได้ · คลิกขวาเปิดเมนู", 5.0)
	# สำหรับทดสอบอัตโนมัติ: ตั้งตัวแปร DEMAK_AUTOTEST="ข้อความ" แล้วเดแม็กจะถามสมองเองตอนเปิด
	var auto := OS.get_environment("DEMAK_AUTOTEST")
	if auto != "":
		get_tree().create_timer(3.0).timeout.connect(_on_submit.bind(auto))
	if OS.get_environment("DEMAK_SNAPSHOT") != "":
		_snapshot(OS.get_environment("DEMAK_SNAPSHOT"))


func _settings() -> Dictionary:
	var raw := FileAccess.get_file_as_string(app_dir.path_join("demak_settings.json"))
	var d = JSON.parse_string(raw) if raw.strip_edges() != "" else null  # เครื่องใหม่ยังไม่มีไฟล์ตั้งค่า
	return d if d is Dictionary else {}


## ขนาดตัวที่เลือกในหน้า 🧩 (body_size: 1 = ขนาดเดิม, 0.5 = ครึ่งเดียว)
func _body_scale() -> float:
	return clampf(float(_settings().get("body_size", 1.0)), 0.4, 1.0)


## ตัวละครมีตัวเดียวแล้ว = แต้ม (18 ธ.ค. โอมเลิกใช้เหมา) · ถ้าไฟล์แต้มหาย จะถอยไปร่าง Live2D/ชิ้นส่วนแบบเดิมเอง
func _body_model() -> String:
	return "taem"


func _load_frames() -> void:
	for n in FRAMES:
		var img := Image.load_from_file(app_dir.path_join("pet").path_join(n + ".png"))
		if img:
			tex[n] = ImageTexture.create_from_image(img)
	# เลือกร่าง: Live2D (pet/live2d) > ชิ้นส่วนขยับได้ (pet/parts) > รูปพิกเซลแบบเดิม
	# ตัวละครที่เลือกไว้ใน 🧩 (body_model): "taem" = แต้ม (pet/taem วาดโดย ChatGPT Astra 18 ธ.ค.) ไม่งั้นเหมา
	var model := _body_model()
	var k := _body_scale()
	if model == "taem":
		var taem := PoseRigScript.new()  # แต้ม 8 ท่า: ท่ามือเปลี่ยนตามอารมณ์ มองตามเมาส์
		if taem.setup(app_dir.path_join("pet/taem"), LIVE2D_H * k):
			rig = taem
			sprite = taem
			sprite_size = taem.size
			sprite.position = Vector2(W / 2.0, H - sprite_size.y / 2.0)
			add_child(sprite)
			print("[demak] ร่างแต้ม")
			return
		taem.free()
	var l2 := Live2DScript.new()
	if l2.setup(app_dir.path_join("pet/live2d"), LIVE2D_H * k, LIVE2D_CROP):
		rig = l2
		sprite = l2
		sprite_size = l2.size
		sprite.position = Vector2(W / 2.0, H - sprite_size.y / 2.0)
		add_child(sprite)
		print("[demak] ร่าง Live2D: ", l2.model_path)
		return
	l2.free()
	var r := RigScript.new()
	if r.setup(app_dir.path_join("pet/parts"), BODY_H * dpi * k):
		rig = r
		sprite = r
		sprite_size = r.size
		sprite.position = Vector2(W / 2.0, H - sprite_size.y / 2.0)
		add_child(sprite)
		return
	r.free()
	if not tex.has("stand"):
		push_error("ไม่เจอรูปเดแม็กในโฟลเดอร์ pet")
		return
	var t: Texture2D = tex["stand"]
	var s := float(max(1, roundi(88.0 * dpi * k / t.get_height())))
	var sp := Sprite2D.new()
	sp.texture = t
	sp.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	sprite = sp
	sprite.scale = Vector2(s, s)
	sprite_size = Vector2(t.get_width(), t.get_height()) * s
	sprite.position = Vector2(W / 2.0, H - sprite_size.y / 2.0)
	add_child(sprite)


func _build_ui() -> void:
	var font := SystemFont.new()
	font.font_names = PackedStringArray(["Leelawadee UI", "Tahoma", "Segoe UI"])
	var theme := Theme.new()
	theme.default_font = font
	theme.default_font_size = int(15 * dpi)

	var box := VBoxContainer.new()
	box.theme = theme
	box.size = Vector2(W, H)
	box.alignment = BoxContainer.ALIGNMENT_END
	box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(box)

	var style := StyleBoxFlat.new()
	style.bg_color = Color("#171a21")
	style.border_color = Color("#7c9cff")
	style.set_border_width_all(2)
	style.set_corner_radius_all(10)
	style.set_content_margin_all(10)

	bubble = PanelContainer.new()
	bubble.add_theme_stylebox_override("panel", style)
	bubble.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	bubble_label = Label.new()
	bubble_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	bubble_label.custom_minimum_size = Vector2(W - 60, 0)
	bubble_label.add_theme_color_override("font_color", Color("#e8eaf0"))
	bubble.add_child(bubble_label)
	bubble.visible = false
	box.add_child(bubble)

	input = LineEdit.new()
	input.placeholder_text = "พิมพ์ข้อความ (Enter ส่ง, Esc ปิด)"
	input.custom_minimum_size = Vector2(W - 40, 0)
	input.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	input.visible = false
	input.text_submitted.connect(_on_submit)
	box.add_child(input)

	var cstyle := StyleBoxFlat.new()
	cstyle.bg_color = Color(0.09, 0.1, 0.13, 0.78)
	cstyle.set_corner_radius_all(int(8 * dpi))
	cstyle.content_margin_left = 8 * dpi
	cstyle.content_margin_right = 8 * dpi
	cstyle.content_margin_top = 1 * dpi
	cstyle.content_margin_bottom = 2 * dpi
	clock_box = PanelContainer.new()
	clock_box.add_theme_stylebox_override("panel", cstyle)
	clock_box.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	clock_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	clock_label = Label.new()
	clock_label.add_theme_font_size_override("font_size", int(12 * dpi))
	clock_label.add_theme_color_override("font_color", Color("#d9d4cf"))
	clock_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	clock_box.add_child(clock_label)
	box.add_child(clock_box)
	_tick_clock()

	spacer = Control.new()
	spacer.custom_minimum_size = Vector2(0, sprite_size.y + 6)
	spacer.mouse_filter = Control.MOUSE_FILTER_IGNORE
	box.add_child(spacer)

	http = HTTPRequest.new()
	http.use_threads = true
	http.request_completed.connect(_on_reply)
	add_child(http)

	events_http = HTTPRequest.new()
	events_http.request_completed.connect(_on_events)
	add_child(events_http)
	mini_http = HTTPRequest.new()
	mini_http.request_completed.connect(_on_mini)
	add_child(mini_http)
	var poll := Timer.new()
	poll.wait_time = 0.8
	poll.autostart = true
	poll.timeout.connect(_poll_events)
	add_child(poll)
	if not test_mode:
		_fetch_study()  # ⏱️ เปิดร่างทีหลังก็เห็นเวลาเรียนที่จับอยู่

	voice_http = HTTPRequest.new()
	voice_http.use_threads = true
	voice_http.request_completed.connect(_on_voice)
	add_child(voice_http)
	parts_http = HTTPRequest.new()
	parts_http.request_completed.connect(_on_parts)
	add_child(parts_http)
	voice_player = AudioStreamPlayer.new()
	voice_player.finished.connect(func():
		if not voice_queue.is_empty():
			_play_next()  # ยังมีท่อนต่อไป พูดต่อเลย
			return
		if state == "talk" and not talking:
			state = "idle"
			timer = 2.0)
	add_child(voice_player)
	# ส่งเสียงพูดผ่านช่องเสียงที่มีตัววัดความดัง ปากของร่างขยับได้จะขยับตามเสียงจริง
	var bus := AudioServer.bus_count
	AudioServer.add_bus(bus)
	AudioServer.set_bus_name(bus, "DemakVoice")
	AudioServer.set_bus_send(bus, "Master")
	AudioServer.add_bus_effect(bus, AudioEffectSpectrumAnalyzer.new())
	voice_player.bus = "DemakVoice"
	spectrum = AudioServer.get_bus_effect_instance(bus, 0) as AudioEffectSpectrumAnalyzerInstance


# ---------- ไอคอนในถาดไอคอน (มุมขวาล่างของจอ) ----------
func _build_tray() -> void:
	if not tex.has("stand") and rig == null:
		return
	var menu := PopupMenu.new()
	menu.add_item("💬 คุย", 0)
	# 18 ธ.ค. โอมให้ลดเมนู: เอา "แปลเกม" (ยังกด Ctrl+Alt+T ได้) กับ "อ่านจอให้หน่อย" (ยังสั่งในแชทได้) ออก
	menu.add_item("เปิดหน้าต่างแชท", 1)
	menu.add_separator()
	menu.add_item("⏸ หยุดเดิน (ยืนนิ่ง ๆ)", 5)
	menu.add_item("กลับไปยืนที่ขอบล่างจอ", 6)
	menu.add_check_item("🕐 แสดงเวลาตลอด", 7)  # 19 ธ.ค. โอมขอ
	menu.add_separator()
	menu.add_item("เก็บร่าง (ซ่อนจากจอ)", 2)
	tray_menu = menu
	_paint_walk()
	menu.id_pressed.connect(_on_tray_menu)
	add_child(menu)

	var img: Image = rig.icon_image() if rig else null
	if img == null:
		if not tex.has("stand"):
			return
		img = (tex["stand"] as Texture2D).get_image()
	var k := maxi(1, 44 / maxi(img.get_width(), img.get_height()))
	img.resize(img.get_width() * k, img.get_height() * k, Image.INTERPOLATE_NEAREST)
	var tray := StatusIndicator.new()
	tray.icon = ImageTexture.create_from_image(img)
	tray.tooltip = "DeskMate"
	add_child(tray)
	tray.menu = tray.get_path_to(menu)


func _on_tray_menu(id: int) -> void:
	match id:
		0:
			_toggle_mini()  # คุย = กล่องแชทข้างร่าง (ช่องพิมพ์เล็กเหนือหัวเอาออกแล้ว โอมขอ 18 ธ.ค.)
		1:
			_wake_brain()  # เปิดแอปเดแม็ก ถ้าเปิดอยู่แล้วจะดึงหน้าต่างแชทขึ้นมาให้
		2:
			get_tree().quit()
		3:
			_on_submit("อ่านจอ ช่วยดูหน้าจอแล้วบอกสั้นๆ ว่ามีอะไร")  # ความสามารถเสริม 👁️
		4:
			_post("/translate_game", {})  # 🎮 แปลเกม: ผลจะส่งกลับมาทาง _poll_events
		5:
			walk_enabled = not walk_enabled
			_paint_walk()
			if not walk_enabled and state == "walk":
				state = "idle"
			_save_place()
		6:
			has_floor = false  # กลับไปใช้ขอบล่างจอ แล้วตกลงไปแบบมีแรงโน้มถ่วง
			_set_layout(false)
			state = "fall"
			vel_y = 0.0
			_save_place()
		7:
			clock_always = not clock_always
			_paint_walk()
			_tick_clock()
			_save_place()


# ---------- ตำแหน่งที่เจ้าของเลือก (จำไว้ข้ามการเปิดปิด) ----------
func _paint_walk() -> void:
	if tray_menu:
		tray_menu.set_item_text(tray_menu.get_item_index(5), "⏸ หยุดเดิน (ยืนนิ่ง ๆ)" if walk_enabled else "▶ เดินต่อ")
		tray_menu.set_item_checked(tray_menu.get_item_index(7), clock_always)


func _sprite_off() -> float:
	return 0.0 if top_mode else H - sprite_size.y


func _set_layout(top: bool) -> void:
	top_mode = top
	if sprite:
		sprite.position.y = sprite_size.y / 2.0 if top else H - sprite_size.y / 2.0
	if spacer:
		var box := spacer.get_parent() as BoxContainer
		box.alignment = BoxContainer.ALIGNMENT_BEGIN if top else BoxContainer.ALIGNMENT_END
		box.move_child(spacer, 0 if top else box.get_child_count() - 1)
		if clock_box:  # ป้ายเวลาติดกับตัวแต้มเสมอ
			box.move_child(clock_box, 1 if top else box.get_child_count() - 2)


func _ground() -> float:
	return floor_y if has_floor else float(screen.end.y - H)


func _place_file() -> String:
	return app_dir.path_join("godot/place.cfg")


func _save_place() -> void:
	if test_mode:
		return  # ทดสอบอยู่: ไม่จำตำแหน่งทับของจริง
	var c := ConfigFile.new()
	c.set_value("place", "x", pos.x)
	c.set_value("place", "floor_y", floor_y)
	c.set_value("place", "has_floor", has_floor)
	c.set_value("place", "top", top_mode)
	c.set_value("place", "walk", walk_enabled)
	c.set_value("place", "clock", clock_always)
	c.save(_place_file())


func _load_place() -> void:
	var c := ConfigFile.new()
	if c.load(_place_file()) != OK:
		return
	floor_y = c.get_value("place", "floor_y", 0.0)
	has_floor = c.get_value("place", "has_floor", false)
	_set_layout(c.get_value("place", "top", false))
	walk_enabled = c.get_value("place", "walk", true)
	clock_always = c.get_value("place", "clock", true)
	_paint_walk()
	pos.x = clampf(c.get_value("place", "x", pos.x), screen.position.x, screen.end.x - W)
	if has_floor:  # จอเปลี่ยนขนาด: กันไม่ให้หลุดจอ
		floor_y = clampf(floor_y, screen.position.y - _sprite_off(), screen.end.y - H)
	pos.y = _ground()
	if not walk_enabled:
		state = "idle"


# ---------- กล่องข้อความจากแอปเดแม็ก (เช่น คำแปลเกมจากปุ่ม Ctrl+Alt+T) ----------
func _post(path: String, data: Dictionary) -> void:
	var port := FileAccess.get_file_as_string(app_dir.path_join("demak_port.txt")).strip_edges()
	if port == "":
		return
	var req := HTTPRequest.new()
	add_child(req)
	req.request_completed.connect(func(_r, _c, _h, _b): req.queue_free())
	req.request("http://127.0.0.1:%s%s" % [port, path], ["Content-Type: application/json"],
		HTTPClient.METHOD_POST, JSON.stringify(data))


func _poll_events() -> void:
	if events_http.get_http_client_status() != HTTPClient.STATUS_DISCONNECTED:
		return  # ครั้งก่อนยังไม่เสร็จ
	var port := FileAccess.get_file_as_string(app_dir.path_join("demak_port.txt")).strip_edges()
	if port != "":
		events_http.request("http://127.0.0.1:%s/events" % port)


func _on_events(result: int, code: int, _headers: PackedStringArray, body: PackedByteArray) -> void:
	if result != HTTPRequest.RESULT_SUCCESS or code != 200:
		return
	var list = JSON.parse_string(body.get_string_from_utf8())
	if typeof(list) != TYPE_ARRAY:
		return
	for ev in list:
		var text: String = ev.get("text", "")
		match ev.get("type", ""):
			"thinking":
				talking = true
				state = "talk"
				_feel("thinking", -1.0)
				say(text)
			"mini":  # กล่องแชทข้างร่างเปิด/ปิด
				mini_open = text == "1"
				mini_last = Vector2.INF
				if mini_open:
					_wake_up()
					state = "idle"
					bubble.visible = study_pending  # ข้อความอยู่ในกล่องแชทแล้ว ไม่ต้องมีฟองซ้อน
					input.visible = false
			"mini_thinking":  # พิมพ์ในกล่องแชทแล้ว รอคำตอบ
				talking = true
				state = "talk"
				_wake_up()
				_feel("thinking", -1.0)
			"mini_live":  # คำตอบกำลังมา: เริ่มพูดทีละท่อนเลย ไม่ต้องรอคิดจบ
				_speak_live(text)
			"mini_reply", "mini_reply_live":  # คำตอบมาแล้ว: ทำหน้าตามอารมณ์ แล้วพูด (ข้อความอยู่ในกล่องแชทแล้ว ไม่ต้องขึ้นฟอง)
				talking = false
				var r := clean(text)
				_feel(emotion_of(r), 8.0 + r.length() * 0.06)
				flap_until = 0.0
				if not voice_player.playing:
					state = "idle"
				timer = 3.0
				if ev.get("type") == "mini_reply":
					_speak(r)  # (mini_reply_live = พูดไปแล้วแบบสายพาน)
			"study":  # ⏱️ นาฬิกาเรียนในแอปเริ่ม/หยุด/สลับเรียน-พัก
				var st = JSON.parse_string(text)
				if typeof(st) == TYPE_DICTIONARY:
					study = st
					clock_next = 0.0
			"translation":
				talking = false
				_feel("", -1.0)
				say(text, 10.0 + text.length() * 0.08)
				state = "idle"
				timer = 4.0
				_speak(text)


func _wake_brain() -> void:
	if DisplayServer.get_name() == "headless":
		return  # ตอนตรวจโค้ดแบบไม่มีหน้าจอ ไม่ต้องไปเปิดแอปจริง
	var exe := app_dir.path_join("Demak.exe")
	if FileAccess.file_exists(exe):
		OS.create_process(exe, [])


func _exit_tree() -> void:
	if test_mode:
		return
	_save_place()  # จำว่าเดแม็กอยู่ตรงไหนตอนปิด
	DirAccess.remove_absolute(app_dir.path_join("godot/.pid"))


# ---------- คุย ----------
func say(text: String, seconds := -1.0) -> void:
	if study_pending:
		study_deferred = text
		return
	bubble_label.text = text
	bubble.visible = true
	bubble_hide_at = (Time.get_ticks_msec() / 1000.0 + seconds) if seconds > 0 else -1.0


# ---------- 💬 กล่องแชทข้างร่าง ----------
func _screen_rect() -> Array:
	# ตัวเดแม็กอยู่ตรงไหนบนจอจริง (พิกเซลจริง) ส่งให้แอปวางกล่องแชทข้าง ๆ
	var r := sprite_rect()
	var p := Vector2(get_window().position) + r.position
	return [int(p.x), int(p.y), int(r.size.x), int(r.size.y)]


func _mini_post(data: Dictionary) -> void:
	var port := FileAccess.get_file_as_string(app_dir.path_join("demak_port.txt")).strip_edges()
	if port == "":
		if data.has("toggle"):
			_wake_brain()  # แอปยังไม่เปิด: เปิดแอปเดแม็กให้ (ไม่ใช้ช่องพิมพ์เล็กเหนือหัวแล้ว)
			say("กำลังเปิด DeskMate รอแป๊บนะ", 3.0)
		return
	if mini_http.get_http_client_status() != HTTPClient.STATUS_DISCONNECTED:
		if not data.has("toggle"):
			return  # แค่บอกตำแหน่ง: ข้ามได้
		mini_http.cancel_request()  # คลิกที่ตัว สำคัญกว่า: ยกเลิกอันเก่าแล้วส่งอันนี้
	data["rect"] = _screen_rect()
	data["scale"] = dpi
	mini_toggling = data.has("toggle")
	mini_last = pos
	mini_http.request("http://127.0.0.1:%s/mini" % port, ["Content-Type: application/json"],
		HTTPClient.METHOD_POST, JSON.stringify(data))


func _toggle_mini() -> void:
	_wake_up()
	if test_mode:
		open_input()
		return
	_mini_post({"toggle": true})


func _on_mini(result: int, code: int, _headers: PackedStringArray, body: PackedByteArray) -> void:
	var d = JSON.parse_string(body.get_string_from_utf8()) if result == HTTPRequest.RESULT_SUCCESS and code == 200 else null
	var was_toggle := mini_toggling
	mini_toggling = false
	if typeof(d) != TYPE_DICTIONARY or not d.get("ok", false):
		if was_toggle:
			_wake_brain()  # ปิดกล่องแชทไว้ใน ⚙️ หรือแอปไม่ตอบ: เปิดหน้าต่างแอปแทน
		return
	mini_open = d.get("open", false)


func open_input() -> void:
	if study_pending:
		return
	_wake_up()
	bubble.visible = false
	input.visible = true
	input.text = ""
	state = "idle"
	timer = 9999.0
	get_window().grab_focus()
	input.grab_focus()


func _on_submit(text: String) -> void:
	input.visible = false
	text = text.strip_edges()
	if text == "":
		timer = 1.0
		return
	var port := FileAccess.get_file_as_string(app_dir.path_join("demak_port.txt")).strip_edges()
	if port == "":
		_wake_brain()
		say("กำลังปลุกสมองอยู่ รอแป๊บแล้วถามใหม่นะ", 6.0)
		timer = 2.0
		return
	talking = true
	state = "talk"
	_wake_up()
	_feel("thinking", -1.0)
	say("…กำลังคิด…")
	var body := JSON.stringify({"text": text, "short": true, "whole": true})
	http.request("http://127.0.0.1:%s/chat" % port, ["Content-Type: application/json"], HTTPClient.METHOD_POST, body)


func _on_reply(result: int, code: int, headers: PackedStringArray, body: PackedByteArray) -> void:
	talking = false
	var reply := body.get_string_from_utf8()
	print("[demak] reply result=", result, " code=", code, " len=", reply.length())
	if result != HTTPRequest.RESULT_SUCCESS or code != 200:
		_wake_brain()
		reply = "ติดต่อสมองไม่ได้ กำลังเปิด DeskMate ให้ รอแป๊บแล้วถามใหม่นะ"
	reply = clean(reply)
	_feel(emotion_of(reply), 8.0 + reply.length() * 0.06)  # ทำหน้าตามอารมณ์ของคำตอบ
	flap_until = 0.0
	say(reply, 7.0 + reply.length() * 0.06)
	state = "idle"
	timer = 3.0
	var live_id := ""
	for h in headers:  # เดแม็กทำเสียงระหว่างคิดไว้แล้ว: ขอเสียงจากเลขนี้ได้เลย
		if h.to_lower().begins_with("x-speech-id:"):
			live_id = h.get_slice(":", 1).strip_edges()
	if live_id != "":
		_speak_live(live_id)
	else:
		_speak(reply)


# ---------- เสียงพูด (ขอเสียงภาษาไทยจากแอปเดแม็ก แล้วเล่นที่นี่) ----------
func _speak(text: String) -> void:
	# พูดทีละท่อน: ขอรายการท่อนก่อน แล้วขอเสียงทีละท่อน ท่อนแรกมาถึงก็เริ่มพูดเลย
	var port := FileAccess.get_file_as_string(app_dir.path_join("demak_port.txt")).strip_edges()
	if port == "" or text == "":
		return
	voice_http.cancel_request()
	parts_http.cancel_request()
	voice_player.stop()
	voice_queue.clear()
	voice_live = ""
	voice_parts = PackedStringArray()
	voice_next = 0
	parts_http.request("http://127.0.0.1:%s/speak_parts" % port, ["Content-Type: application/json"],
		HTTPClient.METHOD_POST, JSON.stringify({"text": text, "if_enabled": true}))


func _speak_live(id: String) -> void:
	voice_http.cancel_request()
	parts_http.cancel_request()
	voice_player.stop()
	voice_queue.clear()
	voice_parts = PackedStringArray()
	voice_live = id
	voice_live_done = false
	voice_next = 0
	_fetch_next_part()


func _on_parts(result: int, code: int, _headers: PackedStringArray, body: PackedByteArray) -> void:
	if result != HTTPRequest.RESULT_SUCCESS or code != 200:
		return
	var d = JSON.parse_string(body.get_string_from_utf8())
	if typeof(d) != TYPE_DICTIONARY:
		return
	voice_parts = PackedStringArray(d.get("parts", []))
	voice_next = 0
	if voice_parts.is_empty() and bubble.visible:
		# ปิดเสียงไว้: ขยับปากเหมือนพูดตามความยาวข้อความแทน
		flap_until = Time.get_ticks_msec() / 1000.0 + clampf(bubble_label.text.length() * 0.05, 1.0, 5.0)
	_fetch_next_part()


func _fetch_next_part() -> void:
	if voice_http.get_http_client_status() != HTTPClient.STATUS_DISCONNECTED:
		return
	var port := FileAccess.get_file_as_string(app_dir.path_join("demak_port.txt")).strip_edges()
	if voice_live != "":
		if voice_live_done:
			return
		voice_http.request("http://127.0.0.1:%s/speak_live?id=%s&i=%d" % [port, voice_live, voice_next])
		voice_next += 1
		return
	if voice_next >= voice_parts.size():
		return
	voice_http.request("http://127.0.0.1:%s/speak" % port, ["Content-Type: application/json"],
		HTTPClient.METHOD_POST, JSON.stringify({"text": voice_parts[voice_next]}))
	voice_next += 1


func _on_voice(result: int, code: int, headers: PackedStringArray, body: PackedByteArray) -> void:
	if voice_live != "" and (result != HTTPRequest.RESULT_SUCCESS or code == 204):
		voice_live_done = true  # พูดครบทุกท่อนแล้ว
	if result == HTTPRequest.RESULT_SUCCESS and code == 200 and not body.is_empty():
		var stream: AudioStream
		if " ".join(headers).to_lower().contains("audio/mpeg"):
			var mp3 := AudioStreamMP3.new()  # เสียง AI ของ Edge มาเป็น MP3
			mp3.data = body
			stream = mp3
		else:
			stream = AudioStreamWAV.load_from_buffer(body)  # เสียง Windows (Pattara) มาเป็น WAV
		if stream:
			voice_queue.append(stream)
	_fetch_next_part.call_deferred()  # ทำเสียงท่อนถัดไปรอไว้ระหว่างพูด
	if not voice_player.playing:
		_play_next()


func _play_next() -> void:
	if voice_queue.is_empty():
		return
	voice_player.stream = voice_queue.pop_front()
	voice_player.play()
	state = "talk"  # ขยับปากตามเสียง


func clean(t: String) -> String:
	var marker := String.chr(0xE000) + "REPLACE" + String.chr(0xE000)  # เดแม็กแก้คำที่หลุดเป็นภาษาจีน: ใช้ฉบับแก้
	if t.contains(marker):
		t = t.get_slice(marker, t.get_slice_count(marker) - 1)
	t = t.get_slice("**แหล่งที่มา**", 0).replace("**", "")
	var re := RegEx.create_from_string("(?m)^#+\\s*")
	t = re.sub(t, "", true).strip_edges()
	return t if t.length() <= 300 else t.substr(0, 300) + "…"


# ---------- เมาส์ ----------
func sprite_rect() -> Rect2:
	if rig and rig.has_method("hit_rect"):  # ร่าง Live2D: รับคลิกเฉพาะช่วงที่มีตัว
		var r: Rect2 = rig.hit_rect()
		return Rect2(sprite.position + r.position, r.size)
	return Rect2(sprite.position - sprite_size / 2.0, sprite_size)


func _drop() -> void:
	# วางตรงไหน อยู่ตรงนั้น (ไม่ตกลงขอบล่างจอ) และจำไว้
	pressed = false
	var sprite_top := pos.y + _sprite_off()  # ตัวเดแม็กอยู่ตรงไหนบนจอจริง ๆ
	# ใกล้ขอบบนจอ: สลับให้ตัวอยู่บนสุดของหน้าต่าง กรอบคำพูดลงไปอยู่ข้างล่าง (หน้าต่างจะได้ไม่ล้นจอด้านบน)
	_set_layout(sprite_top < screen.position.y + (H - sprite_size.y))
	floor_y = clampf(sprite_top - _sprite_off(), screen.position.y - _sprite_off(), screen.end.y - H)
	has_floor = true
	pos.y = floor_y
	state = "idle"
	timer = 3.0
	_save_place()


func _input(e: InputEvent) -> void:
	if e is InputEventMouseButton:
		var mb := e as InputEventMouseButton
		if mb.button_index == MOUSE_BUTTON_LEFT:
			if mb.pressed and study_pending and (bubble.get_global_rect().has_point(mb.position) or sprite_rect().has_point(mb.position)):
				_ack_study()
				return
			if mb.pressed and sprite_rect().has_point(mb.position):
				_wake_up()
				pressed = true
				moved = false
				drag_start = Vector2(DisplayServer.mouse_get_position())
				drag_offset = pos - drag_start
			elif not mb.pressed and pressed:
				pressed = false
				if moved:
					_drop()
				else:
					_toggle_mini()
		elif mb.button_index == MOUSE_BUTTON_RIGHT and mb.pressed and sprite_rect().has_point(mb.position):
			# คลิกขวา = เมนู (หยุดเดิน / คุย / แปลเกม / เก็บร่าง ฯลฯ) แบบเดียวกับเมนูในถาดไอคอน
			tray_menu.popup(Rect2i(DisplayServer.mouse_get_position(), Vector2i.ZERO))
	elif e is InputEventKey and e.pressed and (e as InputEventKey).keycode == KEY_ESCAPE and input.visible:
		input.visible = false
		timer = 1.0


# ---------- ทุกเฟรม ----------
func _ack_study() -> void:
	study_pending = false
	bubble.visible = false
	if study_deferred != "":
		say(study_deferred, 9.0)
		study_deferred = ""


func _study_chime() -> void:
	var wav := AudioStreamWAV.new()
	wav.format = AudioStreamWAV.FORMAT_16_BITS
	wav.mix_rate = 22050
	var samples := PackedByteArray()
	samples.resize(22050)
	for i in range(11025):
		var t := float(i) / 22050.0
		var a := sin(TAU * 660.0 * t) + 0.6 * sin(TAU * 990.0 * t)
		samples.encode_s16(i * 2, int(5200.0 * a * minf(1.0, t * 80.0) * exp(-9.0 * t)))
	wav.data = samples
	var chime := AudioStreamPlayer.new()
	add_child(chime)
	chime.stream = wav
	chime.finished.connect(chime.queue_free)
	chime.play()


# นับต่อจากเวลาจบเดิมได้แม้ WebView ถูกพักหรือปิดไปแล้ว
func _advance_study(now: float) -> void:
	if study.get("mode", "idle") == "idle":
		if study_pending:
			_ack_study()
		return
	var end_at := float(study.get("end", 0))
	var work := int(study.get("minutes", 25))
	var rest := int(study.get("rest", 5))
	if not study.get("paused", false) and end_at > 0 and end_at <= now:
		var cycle := float((work + rest) * 60)
		end_at += floorf((now - end_at) / cycle) * cycle
		while end_at <= now:
			study.finished = end_at
			study.mode = "break" if study.mode == "study" else "study"
			end_at += (rest if study.mode == "break" else work) * 60
		study.end = end_at
	var finished := roundi(float(study.get("finished", 0)) * 1000.0)
	if finished <= study_last:
		return
	study_last = finished
	var on_break: bool = study.mode == "break"
	var message := "ครบ %d นาทีแล้ว พักสายตากันนะ" % work if on_break else "พักครบแล้ว มาเรียนต่อกัน"
	_wake_up()
	_feel("happy" if on_break else "surprised", 5.0)
	study_pending = false
	say(message + "\nแตะเพื่อรับทราบ")
	study_pending = true
	if not test_mode:
		get_window().always_on_top = false
		get_window().always_on_top = true
		DisplayServer.window_request_attention()
		_study_chime()
		if _settings().get("voice", true):
			var port := FileAccess.get_file_as_string(app_dir.path_join("demak_port.txt")).strip_edges()
			if port != "":
				_speak(message)
			else:
				var voices := DisplayServer.tts_get_voices_for_language("th")
				if not voices.is_empty():
					DisplayServer.tts_speak(message, voices[0])


func _tick_clock() -> void:
	if clock_label == null:
		return
	_advance_study(Time.get_unix_time_from_system())
	var mode: String = study.get("mode", "idle")
	var studying := mode == "study" or mode == "break"
	clock_box.visible = clock_always or studying
	if studying:
		var left: float = float(study.get("left", 0.0)) if study.get("paused", false) \
			else maxf(0.0, float(study.get("end", 0.0)) - Time.get_unix_time_from_system())
		var sec := int(ceil(left))
		clock_label.text = "%s %02d:%02d%s" % ["เรียน" if mode == "study" else "พัก", sec / 60, sec % 60,
			" ·หยุด" if study.get("paused", false) else ""]
		clock_label.add_theme_color_override("font_color", Color("#f2acb9") if mode == "study" else Color("#91dfc6"))
	else:
		var t := Time.get_time_dict_from_system()
		clock_label.text = "%02d:%02d" % [t.hour, t.minute]
		clock_label.add_theme_color_override("font_color", Color("#d9d4cf"))


func _fetch_study() -> void:
	var port := FileAccess.get_file_as_string(app_dir.path_join("demak_port.txt")).strip_edges()
	if port == "":
		return
	var req := HTTPRequest.new()
	add_child(req)
	req.request_completed.connect(func(r, c, _h, b):
		if r == HTTPRequest.RESULT_SUCCESS and c == 200:
			var st = JSON.parse_string(b.get_string_from_utf8())
			if typeof(st) == TYPE_DICTIONARY:
				study = st
		req.queue_free())
	req.request("http://127.0.0.1:%s/study" % port)


func _process(d: float) -> void:
	if sprite == null:
		return
	clock_next -= d
	if clock_next <= 0.0:
		clock_next = 0.5
		_tick_clock()
	anim_t += d
	# ประหยัดเครื่อง: ยืนเฉย ๆ วาด 30 ภาพ/วินาทีก็พอ ตอนถูกลากหรือตกค่อยวาด 60 ให้ลื่น
	Engine.max_fps = 60 if pressed or state == "fall" else 30
	var frame := "stand"
	# กำลังลาก: ยึดตามตำแหน่งเมาส์จริงทุกเฟรม (ไม่พึ่งเหตุการณ์เมาส์ ลากเร็วแค่ไหนก็ไม่หลุด)
	if pressed:
		if not Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT) and moved:
			_drop()
		else:
			var m := Vector2(DisplayServer.mouse_get_position())
			if moved or m.distance_to(drag_start) > 6.0:
				moved = true
				state = "held"
				pos = m + drag_offset
	var ground := _ground()
	match state:
		"walk":
			pos.x += dir * SPEED * dpi * d
			if pos.x <= screen.position.x:
				pos.x = screen.position.x
				dir = 1
			elif pos.x >= screen.end.x - W:
				pos.x = screen.end.x - W
				dir = -1
			frame = "walk1" if int(anim_t * 6.0) % 2 == 0 else "walk2"
			timer -= d
			if timer <= 0.0:
				state = "idle"
				timer = randf_range(2.0, 6.0)
		"idle":
			frame = "blink" if fmod(anim_t, 4.0) < 0.15 else "stand"
			timer -= d
			if timer <= 0.0 and not talking and not input.visible and not mini_open and walk_enabled and not _sleepy():
				state = "walk"
				dir = [-1, 1].pick_random()
				timer = randf_range(3.0, 9.0)
		"talk":
			frame = "talk" if int(anim_t * 5.0) % 2 == 0 else "stand"
		"held":
			frame = "walk1" if int(anim_t * 10.0) % 2 == 0 else "walk2"  # ดิ้นขาตอนถูกหิ้ว
		"fall":
			vel_y += GRAVITY * dpi * d
			pos.y += vel_y * d
			frame = "walk1"
			if pos.y >= ground:
				pos.y = ground
				if vel_y > 900.0 * dpi:
					vel_y = -vel_y * 0.35  # เด้ง!
				else:
					state = "talk" if talking else "idle"
					timer = 1.5
	if state != "held" and state != "fall":
		pos.y = ground

	if rig:
		_update_mouth(d)
		if state == "idle" and not _sleepy() and Time.get_ticks_msec() / 1000.0 - last_active > _sleep_after():
			_feel("sleepy", -1.0)  # ไม่มีใครเล่นด้วยนาน ๆ: ง่วง
		rig.tick(d, state, mouth_level, _look_dir(), dir)
	else:
		var sp := sprite as Sprite2D
		sp.texture = tex.get(frame, tex["stand"])
		sp.flip_h = dir < 0
	if not test_mode:
		get_window().position = Vector2i(pos)
		if mini_open and pos.distance_to(mini_last) > 3.0:
			_mini_post({"move": true})  # ร่างถูกลากไป กล่องแชทตามไปด้วย

	if bubble_hide_at > 0.0 and Time.get_ticks_msec() / 1000.0 > bubble_hide_at and not talking:
		bubble.visible = false
		bubble_hide_at = -1.0
	_update_passthrough()


func _update_passthrough() -> void:
	# ให้รับคลิกเฉพาะตัวเดแม็กและกรอบคำพูด ส่วนอื่นคลิกทะลุไปโดนโปรแกรมข้างหลังได้
	# ⚠️ บน Windows ส่วนที่อยู่นอกกรอบนี้จะ "ไม่ถูกวาด" ด้วย: อะไรที่อยากให้เห็นต้องอยู่ในรายการข้างล่าง
	# (1.3.1: ลืมใส่ป้ายเวลา ป้ายเลยหายบนจอจริง ทั้งที่ทดสอบในภาพจำลองเห็น)
	var r := sprite_rect()
	if pressed:  # กำลังลาก: ให้ทั้งหน้าต่างรับเมาส์ จะได้ไม่หลุด
		r = Rect2(Vector2.ZERO, Vector2(W, H))
	for c in [bubble, input, clock_box]:
		if c.visible:
			r = r.merge(c.get_global_rect())
	if r == last_passthrough:
		return
	last_passthrough = r
	DisplayServer.window_set_mouse_passthrough(PackedVector2Array([
		r.position, Vector2(r.end.x, r.position.y), r.end, Vector2(r.position.x, r.end.y)]))


# ---------- ร่างขยับได้: อารมณ์ ปาก สายตา ----------
## ทายอารมณ์จากคำตอบ (ดูจากอีโมจิและคำ) คืน "" ถ้าไม่ชัด = หน้าปกติ
func emotion_of(text: String) -> String:
	var best := ""
	var best_n := 0
	for e in EMOTION_WORDS:
		var n := 0
		for w in EMOTION_WORDS[e]:
			n += text.count(w)
		if n > best_n:
			best = e
			best_n = n
	return best


func _feel(e: String, seconds: float) -> void:
	if rig:
		rig.set_emotion(e, seconds)


func _sleep_after() -> float:
	var h: int = Time.get_datetime_dict_from_system()["hour"]
	return SLEEP_AFTER / 3.0 if (h >= 23 or h < 6) else SLEEP_AFTER  # ดึกแล้วง่วงเร็ว


func _sleepy() -> bool:
	return rig != null and rig.emotion == "sleepy"


func _wake_up() -> void:
	last_active = Time.get_ticks_msec() / 1000.0
	if _sleepy():
		_feel("surprised", 1.2)  # สะดุ้งตื่น


## ทิศที่ให้มอง: ไปทางเมาส์ (ไกลแค่ไหนก็มองได้ แต่ขยับตาไม่เกิน 1 ช่อง)
func _look_dir() -> Vector2:
	var eye := Vector2(get_window().position) + sprite.position - Vector2(0, sprite_size.y * 0.2)
	var v := Vector2(DisplayServer.mouse_get_position()) - eye
	if v.length() < 4.0:
		return Vector2.ZERO
	return v / maxf(v.length(), 160.0 * dpi)


## ปากตามเสียงพูด: วัดความดังตอนนี้เทียบกับเสียงที่ดังที่สุดเมื่อกี้ (เสียงเบาหรือดังก็ขยับพอดี)
func _update_mouth(d: float) -> void:
	if force_mouth >= 0:
		mouth_level = force_mouth
		return
	var lvl := 0
	if voice_player.playing and spectrum:
		var m := spectrum.get_magnitude_for_frequency_range(80.0, 4000.0).length()
		voice_peak = maxf(voice_peak * (1.0 - d * 0.5), m)
		var r := m / maxf(voice_peak, 0.0001)
		lvl = 2 if r > 0.55 else (1 if r > 0.2 else 0)
	elif Time.get_ticks_msec() / 1000.0 < flap_until:
		lvl = [0, 1, 2, 1][int(anim_t * 10.0) % 4]
	# กันปากสั่นเร็วเกินไป: เปลี่ยนท่าปากได้ทุก 0.07 วินาที
	mouth_hold -= d
	if lvl != mouth_level and mouth_hold <= 0.0:
		mouth_level = lvl
		mouth_hold = 0.07


## โหมดทดสอบ: ถ่ายรูปร่างทุกสีหน้าเก็บเป็นไฟล์ แล้วปิดเอง (ใช้ตรวจว่าร่างประกอบถูก)
func _snapshot(path: String) -> void:
	await get_tree().process_frame
	bubble.visible = false
	walk_enabled = false
	state = "idle"
	timer = 9999.0
	var shots: Array[Image] = []
	var faces := ["", "happy", "sad", "surprised", "thinking", "awkward", "angry", "sleepy"]
	for e in faces:
		if rig:
			rig.set_emotion(e, -1.0)
		for i in (40 if rig is Live2DScript else 3):
			await get_tree().process_frame
		var img := get_viewport().get_texture().get_image()
		shots.append(img.get_region(Rect2i(sprite_rect())))
	# ท่าพูด (อ้าปาก) และท่าเดิน
	force_mouth = 2
	if rig:
		rig.set_emotion("", -1.0)
	for i in (40 if rig is Live2DScript else 3):
		await get_tree().process_frame
	shots.append(get_viewport().get_texture().get_image().get_region(Rect2i(sprite_rect())))
	var w := shots[0].get_width()
	var sheet := Image.create(w * shots.size(), shots[0].get_height(), false, Image.FORMAT_RGBA8)
	for i in shots.size():
		var s2 := shots[i]
		s2.convert(Image.FORMAT_RGBA8)
		sheet.blit_rect(s2, Rect2i(Vector2i.ZERO, s2.get_size()), Vector2i(i * w, 0))
	sheet.save_png(path)
	print("[demak] snapshot saved ", path, " rig=", rig != null)
	get_tree().quit()
