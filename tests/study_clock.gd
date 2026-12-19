extends SceneTree

func _initialize() -> void:
	call_deferred("run")

func run() -> void:
	var body = load("res://main.tscn").instantiate()
	root.add_child(body)
	body.study = {"mode":"study", "end":1000.0, "minutes":25, "rest":5, "paused":true}
	body._advance_study(1001)
	assert(not body.study_pending)
	body.study.paused = false
	body._advance_study(1001)
	assert(body.study_pending and body.study.mode == "break" and body.study.end == 1300.0)
	assert(body.bubble_label.text.contains("25") and body.bubble_hide_at < 0)
	body.say("ข้อความถัดไป", 2)
	assert(body.bubble_label.text.contains("พักสายตา"))
	var click := InputEventMouseButton.new()
	click.button_index = MOUSE_BUTTON_LEFT
	click.pressed = true
	click.position = body.sprite_rect().get_center()
	body._input(click)
	body._advance_study(1200)
	assert(not body.study_pending and body.bubble_label.text == "ข้อความถัดไป")
	body._advance_study(1301)
	assert(body.study_pending and body.bubble_label.text.contains("เรียนต่อ"))
	body.study = {"mode":"idle"}
	body._advance_study(1302)
	assert(not body.study_pending)
	print("PASS study clock")
	quit()
