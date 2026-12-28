extends CanvasLayer
## Menus and score, drawn like a manga page: ink borders, slanted letters, dot shading.
## The paper is the vet's pink carbon-copy form.

signal start_pressed
signal again_pressed
signal home_pressed
signal pause_pressed
signal resume_pressed
signal sound_pressed
signal chaser_pressed

const PAPER := Color("ffc4d3")
const COPY_YELLOW := Color("ffe98a")
const COPY_WHITE := Color("f6f2ff")
const VIOLET := Color("3f2f96")
const NIGHT := Color("1e1638")
const STAMP := Color("d3203f")
const TAPE := Color("ffd21f")
const TEAL := Color("2cc7b2")

const INK := Color("170a22")

var _heavy := _slanted(_font(["Arial Black", "Franklin Gothic Heavy", "Impact", "Roboto"], 900), 0.20)
var _form := _font(["Franklin Gothic Medium", "Trebuchet MS", "Arial", "Roboto"], 500)
var _hand := _font(["Segoe Print", "Ink Free", "Comic Sans MS", "casual"], 700)

var _root: Control
var _title: Control
var _letters: Array[Control] = []
var _title_low: Control
var _best_label: Label
var _hud: Control
var _score: Label
var _fish: Label
var _danger: ColorRect
var _pops: Control
var _hint: Label
var _pause: Control
var _over: Control
var _flash: ColorRect
var _chaser_button: Button
var _sound_buttons: Array[Button] = []


## Three claw marks, torn through the picture behind the title.
class Claws extends Control:
	func _draw() -> void:
		for layer in 2:
			for i in 3:
				var a := Vector2(size.x * (0.62 + i * 0.17), -10.0 + i * 22.0)
				var b := Vector2(size.x * (0.02 + i * 0.17), size.y - 40.0 + i * 26.0)
				var across := (b - a).normalized().orthogonal()
				var pts := PackedVector2Array()
				var fat := 34.0 if layer == 0 else 22.0
				for k in 13:
					var t := k / 12.0
					pts.append(a.lerp(b, t) + across * sin(t * PI) * (fat + sin(k * 7.0 + i) * 3.0))
				for k in range(11, 0, -1):
					var t := k / 12.0
					pts.append(a.lerp(b, t) - across * sin(t * PI) * (fat * 0.55 + sin(k * 5.0 + i) * 2.0))
				draw_colored_polygon(pts, Color("170a22") if layer == 0 else Color("e4163a"))


## A jagged balloon for shouted words.
class Shout extends Control:
	var paint := Color("ffd21f")
	func _draw() -> void:
		for grow: float in [9.0, 0.0]:
			var pts := PackedVector2Array()
			for i in 36:
				var far := 1.0 if i % 2 == 0 else 0.80 + 0.06 * sin(i * 2.3)
				if i % 4 == 0:
					far += 0.10 * sin(i * 1.7)
				var a := i * TAU / 36.0
				pts.append(size * 0.5 + Vector2(cos(a) * (size.x * 0.5 * far + grow), sin(a) * (size.y * 0.5 * far + grow)))
			draw_colored_polygon(pts, Color("170a22") if grow > 0.0 else paint)


## A little gold fish for the counter.
class FishIcon extends Control:
	func _draw() -> void:
		var c := size * 0.5
		var gold := Color("ffc21f")
		var body := PackedVector2Array()
		for i in 24:
			var a := i * TAU / 24.0
			body.append(c + Vector2(cos(a) * 20.0 + 5.0, sin(a) * 13.0))
		var tail := PackedVector2Array([c + Vector2(-10, 0), c + Vector2(-27, -13), c + Vector2(-27, 13)])
		for grow: float in [5.0, 0.0]:
			var col := Color("1e1638") if grow > 0.0 else gold
			draw_colored_polygon(body, col)
			draw_colored_polygon(tail, col)
			if grow > 0.0:
				draw_polyline(body + PackedVector2Array([body[0]]), col, grow * 2.0)
				draw_polyline(tail + PackedVector2Array([tail[0]]), col, grow * 2.0)
		draw_circle(c + Vector2(15, -4), 3.0, Color("1e1638"))


## Two bars. Drawn, so it does not depend on a font having the symbol.
class PauseIcon extends Control:
	func _draw() -> void:
		for x: float in [-11.0, 5.0]:
			draw_rect(Rect2(size * 0.5 + Vector2(x, -15.0), Vector2(8, 30)), Color("1e1638"))


static func _slanted(base: Font, by: float) -> FontVariation:
	var f := FontVariation.new()
	f.base_font = base
	f.variation_transform = Transform2D(Vector2(1, by), Vector2(0, 1), Vector2.ZERO)
	return f


static func _font(names: Array, weight: int) -> SystemFont:
	var f := SystemFont.new()
	f.font_names = PackedStringArray(names)
	f.font_weight = weight
	f.multichannel_signed_distance_field = false
	return f


func _ready() -> void:
	_root = Control.new()
	_root.set_anchors_preset(Control.PRESET_FULL_RECT)
	_root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_root)
	_build_hud()
	_build_title()
	_build_pause()
	_build_over()
	_flash = ColorRect.new()
	_flash.set_anchors_preset(Control.PRESET_FULL_RECT)
	_flash.color = Color(1, 1, 1, 0)
	_flash.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_root.add_child(_flash)


# ---------------------------------------------------------------- pieces

## A 720 wide column in the middle of the screen, full height.
func _column() -> Control:
	var c := Control.new()
	c.anchor_left = 0.5
	c.anchor_right = 0.5
	c.anchor_bottom = 1.0
	c.offset_left = -360
	c.offset_right = 360
	c.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_root.add_child(c)
	return c


func _label(parent: Control, words: String, font: Font, size: int, col: Color, rect: Rect2, align := HORIZONTAL_ALIGNMENT_LEFT) -> Label:
	var l := Label.new()
	l.text = words
	l.add_theme_font_override("font", font)
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", col)
	l.horizontal_alignment = align
	l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	l.position = rect.position
	l.size = rect.size
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	parent.add_child(l)
	return l


func _box(col: Color, skew := 0.0, radius := 3) -> StyleBoxFlat:
	var s := StyleBoxFlat.new()
	s.bg_color = col
	s.set_corner_radius_all(radius)
	s.skew = Vector2(skew, 0)
	return s


## A box with a thick ink edge and a hard shadow.
func _ink_box(col: Color, skew := 0.0, edge := 6, drop := 8.0) -> StyleBoxFlat:
	var s := _box(col, skew, 2)
	s.set_border_width_all(edge)
	s.border_color = INK
	s.shadow_color = Color(INK, 0.85)
	s.shadow_size = 1
	s.shadow_offset = Vector2(drop, drop)
	s.anti_aliasing_size = 0.8
	return s


## Printed dots that get bigger towards one corner.
func _dots(parent: Control, rect: Rect2, col: Color, strong := 0.8) -> void:
	var d := ColorRect.new()
	d.position = rect.position
	d.size = rect.size
	d.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var m := ShaderMaterial.new()
	m.shader = load("res://shaders/dots.gdshader")
	m.set_shader_parameter("ink", col)
	m.set_shader_parameter("size", rect.size)
	m.set_shader_parameter("strong", strong)
	d.material = m
	parent.add_child(d)


func _button(parent: Control, words: String, rect: Rect2, col: Color, text_col: Color, size: int, what: Signal) -> Button:
	var b := Button.new()
	b.text = words
	b.position = rect.position
	b.size = rect.size
	b.add_theme_font_override("font", _heavy)
	b.add_theme_font_size_override("font_size", size)
	for state: String in ["font_color", "font_hover_color", "font_pressed_color", "font_focus_color", "font_hover_pressed_color"]:
		b.add_theme_color_override(state, text_col)
	var normal := _ink_box(col, 0.16)
	var hover := _ink_box(col.lightened(0.35), 0.16)
	var down := _ink_box(col.darkened(0.08), 0.16, 6, 1.0)
	down.expand_margin_left = -6
	down.expand_margin_top = -6
	down.expand_margin_right = 6
	down.expand_margin_bottom = 6
	var focus := _box(Color(0, 0, 0, 0), 0.16, 2)
	focus.set_border_width_all(5)
	focus.border_color = Color.WHITE
	focus.set_expand_margin_all(7)
	b.add_theme_stylebox_override("normal", normal)
	b.add_theme_stylebox_override("hover", hover)
	b.add_theme_stylebox_override("pressed", down)
	b.add_theme_stylebox_override("focus", focus)
	b.pressed.connect(func() -> void: what.emit())
	parent.add_child(b)
	return b


func _sheet(parent: Control, rect: Rect2, col: Color, turn := 0.0) -> Panel:
	var p := Panel.new()
	p.position = rect.position
	p.size = rect.size
	p.pivot_offset = rect.size * 0.5
	p.rotation = turn
	p.add_theme_stylebox_override("panel", _ink_box(col, 0.0, 5, 5.0))
	p.mouse_filter = Control.MOUSE_FILTER_IGNORE
	parent.add_child(p)
	return p


## The form comes in three copies: white, yellow and pink on top.
func _form_paper(parent: Control, rect: Rect2) -> Panel:
	_sheet(parent, rect, COPY_WHITE, 0.035)
	_sheet(parent, rect, COPY_YELLOW, -0.022)
	var top := _sheet(parent, rect, PAPER)
	_dots(top, Rect2(6, 6, rect.size.x - 12, rect.size.y - 12), Color("ff8fb0"))
	return top


func _rule(parent: Control, y: float, from: float, to: float, col := VIOLET, thick := 2.0) -> void:
	var r := ColorRect.new()
	r.color = Color(col, 0.55)
	r.position = Vector2(from, y)
	r.size = Vector2(to - from, thick)
	r.mouse_filter = Control.MOUSE_FILTER_IGNORE
	parent.add_child(r)


# ---------------------------------------------------------------- start screen

func _build_title() -> void:
	_title = _column()
	var logo := Control.new()
	logo.size = Vector2(720, 520)
	logo.pivot_offset = Vector2(360, 260)
	logo.rotation = -0.075
	logo.position.y = 14
	logo.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_title.add_child(logo)
	var claws := Claws.new()
	claws.position = Vector2(40, 30)
	claws.size = Vector2(660, 560)
	claws.mouse_filter = Control.MOUSE_FILTER_IGNORE
	logo.add_child(claws)
	_letters.append(claws)
	claws.set_meta("home", claws.position)
	claws.set_meta("turn", 0.0)
	var fat := _slanted(_font(["Arial Black", "Impact", "Roboto"], 900), 0.16)
	# word, letter size, height, shift to the side, colours from top to bottom
	for line: Array in [["CAT", 225, 0.0, -90.0, Color("fff27a"), Color("ff7a12")], ["ESCAPE", 168, 214.0, 0.0, Color("ffffff"), Color("8fe3ff")], ["PLAN", 215, 356.0, 60.0, Color("fff27a"), Color("ff7a12")]]:
		var total := 0.0
		for i in (line[0] as String).length():
			total += fat.get_string_size(line[0][i], HORIZONTAL_ALIGNMENT_LEFT, -1, roundi(line[1] * (1.14 if i == 0 else 1.0))).x * 0.93
		var x: float = 350.0 - total * 0.5 + line[3]   # the number is the shift away from the middle
		for i in (line[0] as String).length():
			var c: String = line[0][i]
			var size: int = roundi(line[1] * (1.14 if i == 0 else 1.0))
			var w := fat.get_string_size(c, HORIZONTAL_ALIGNMENT_LEFT, -1, size).x
			var one := Control.new()
			one.position = Vector2(x, line[2] - (size - line[1]) * 0.8)
			one.size = Vector2(w, size * 1.2)
			one.pivot_offset = one.size * 0.5
			one.mouse_filter = Control.MOUSE_FILTER_IGNORE
			logo.add_child(one)
			# layers: ink, white, ink, paint. The z numbers keep a letter's edge from covering its neighbour.
			for k in 4:
				var l := _label(one, c, fat, size, [INK, Color.WHITE, INK, Color.WHITE][k], Rect2(Vector2(5, 8) if k == 0 else Vector2.ZERO, one.size))
				l.z_index = k
				if k < 3:
					l.add_theme_constant_override("outline_size", [54, 36, 18][k])
					l.add_theme_color_override("font_outline_color", [INK, Color.WHITE, INK][k])
				else:
					var m := ShaderMaterial.new()
					m.shader = load("res://shaders/letter.gdshader")
					m.set_shader_parameter("top", line[4])
					m.set_shader_parameter("low", line[5])
					m.set_shader_parameter("tall", one.size.y)
					l.material = m
			one.set_meta("home", one.position)
			one.set_meta("turn", 0.0)
			_letters.append(one)
			x += w * 0.93

	_title_low = Control.new()
	_title_low.anchor_top = 1.0
	_title_low.anchor_bottom = 1.0
	_title_low.offset_top = -346
	_title_low.offset_right = 720
	_title_low.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_title.add_child(_title_low)
	var start := _button(_title_low, "Break out!", Rect2(120, -6, 480, 130), TAPE, NIGHT, 58, start_pressed)
	start.name = "Start"
	var strip := _sheet(_title_low, Rect2(130, 152, 300, 66), PAPER, -0.012)
	_best_label = _label(strip, "", _hand, 30, VIOLET, Rect2(0, 0, 300, 66), HORIZONTAL_ALIGNMENT_CENTER)
	var sound := _button(_title_low, "", Rect2(446, 152, 144, 66), COPY_WHITE, VIOLET, 20, sound_pressed)
	_sound_buttons.append(sound)
	_chaser_button = _button(_title_low, "", Rect2(130, 236, 460, 66), COPY_WHITE, VIOLET, 26, chaser_pressed)
	_chaser_button.name = "Chaser"


# ---------------------------------------------------------------- while running

func _build_hud() -> void:
	_danger = ColorRect.new()
	_danger.set_anchors_preset(Control.PRESET_FULL_RECT)
	var dm := ShaderMaterial.new()
	dm.shader = load("res://shaders/danger.gdshader")
	_danger.material = dm
	_danger.visible = false
	_danger.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_root.add_child(_danger)

	_hud = Control.new()
	_hud.set_anchors_preset(Control.PRESET_FULL_RECT)
	_hud.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_root.add_child(_hud)
	var corner := Control.new()   # top right corner of the screen
	corner.anchor_left = 1.0
	corner.anchor_right = 1.0
	corner.offset_left = -720
	corner.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_hud.add_child(corner)
	var middle := Control.new()   # top middle
	middle.anchor_left = 0.5
	middle.anchor_right = 0.5
	middle.offset_left = -360
	middle.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_hud.add_child(middle)
	_score = _label(corner, "0", _heavy, 76, Color.WHITE, Rect2(260, 22, 430, 92), HORIZONTAL_ALIGNMENT_RIGHT)
	_fish = _label(corner, "0", _heavy, 44, Color("ffd76a"), Rect2(390, 112, 238, 58), HORIZONTAL_ALIGNMENT_RIGHT)
	for l: Label in [_score, _fish]:
		l.add_theme_constant_override("outline_size", 20)
		l.add_theme_color_override("font_outline_color", INK)
	var icon := FishIcon.new()
	icon.position = Vector2(632, 112)
	icon.size = Vector2(62, 58)
	icon.mouse_filter = Control.MOUSE_FILTER_IGNORE
	corner.add_child(icon)
	var pause := _button(_hud, "", Rect2(28, 34, 88, 88), COPY_WHITE, NIGHT, 30, pause_pressed)
	pause.focus_mode = Control.FOCUS_NONE
	pause.tooltip_text = "Pause"
	var bars := PauseIcon.new()
	bars.size = Vector2(88, 80)
	bars.mouse_filter = Control.MOUSE_FILTER_IGNORE
	pause.add_child(bars)

	_pops = Control.new()
	_pops.mouse_filter = Control.MOUSE_FILTER_IGNORE
	middle.add_child(_pops)
	_hint = _label(middle, "", _heavy, 34, NIGHT, Rect2(60, 250, 600, 84), HORIZONTAL_ALIGNMENT_CENTER)
	_hint.add_theme_stylebox_override("normal", _ink_box(TAPE, 0.16))
	_hint.pivot_offset = Vector2(300, 42)
	_hint.visible = false


func set_score(score: int, fish: int) -> void:
	_score.text = _number(score)
	_fish.text = _number(fish)


func set_danger(amount: float) -> void:
	_danger.visible = amount > 0.01
	var m: ShaderMaterial = _danger.material
	m.set_shader_parameter("amount", amount * (0.8 + 0.2 * sin(Time.get_ticks_msec() * 0.012)))
	m.set_shader_parameter("frame", floorf(Time.get_ticks_msec() * 0.012))


func pop_text(words: String, bad := false) -> void:
	for old in _pops.get_children():
		old.queue_free()
	var wide := maxf(_heavy.get_string_size(words, HORIZONTAL_ALIGNMENT_LEFT, -1, 40).x + 130.0, 300.0)
	var c := Shout.new()
	c.paint = Color("ff3355") if bad else TAPE
	c.size = Vector2(wide, 150)
	c.position = Vector2(360 - wide * 0.5, 200)
	c.pivot_offset = c.size * 0.5
	c.rotation = -0.06
	c.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_pops.add_child(c)
	var l := _label(c, words, _heavy, 40, Color.WHITE if bad else INK, Rect2(0, 0, wide, 146), HORIZONTAL_ALIGNMENT_CENTER)
	if bad:
		l.add_theme_constant_override("outline_size", 14)
		l.add_theme_color_override("font_outline_color", INK)
	c.scale = Vector2(0.4, 0.4)
	var t := c.create_tween()
	t.tween_property(c, "scale", Vector2.ONE, 0.16).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	t.tween_interval(0.5)
	t.tween_property(c, "modulate:a", 0.0, 0.15)
	t.tween_callback(c.queue_free)


func hint(words: String) -> void:
	_hint.visible = words != ""
	_hint.text = words
	if words != "":
		_hint.scale = Vector2(0.8, 0.8)
		_hint.create_tween().tween_property(_hint, "scale", Vector2.ONE, 0.2).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)


# ---------------------------------------------------------------- pause

func _build_pause() -> void:
	_pause = Control.new()
	_pause.set_anchors_preset(Control.PRESET_FULL_RECT)
	_root.add_child(_pause)
	var shade := ColorRect.new()
	shade.color = Color(NIGHT, 0.6)
	shade.set_anchors_preset(Control.PRESET_FULL_RECT)
	_pause.add_child(shade)
	var c := Control.new()
	c.anchor_left = 0.5
	c.anchor_top = 0.5
	c.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_pause.add_child(c)
	var p := _form_paper(c, Rect2(-270, -300, 540, 600))
	_label(p, "Paused", _heavy, 58, VIOLET, Rect2(40, 26, 460, 84))
	_rule(p, 116, 40, 500, VIOLET, 4)
	_button(p, "Keep running", Rect2(50, 150, 440, 104), TAPE, NIGHT, 40, resume_pressed).name = "Resume"
	_button(p, "Start again", Rect2(50, 284, 440, 84), COPY_WHITE, VIOLET, 32, again_pressed)
	_button(p, "Back to the clinic", Rect2(50, 388, 440, 84), COPY_WHITE, VIOLET, 32, home_pressed)
	_sound_buttons.append(_button(p, "", Rect2(50, 492, 440, 70), COPY_WHITE, VIOLET, 28, sound_pressed))
	_pause.visible = false


func show_pause(on: bool, sound: bool) -> void:
	_pause.visible = on
	set_sound(sound)
	if on:
		_pause.find_child("Resume", true, false).grab_focus()


# ---------------------------------------------------------------- caught

func _build_over() -> void:
	_over = _column()
	_over.visible = false


func show_over(info: Dictionary) -> void:
	for c in _over.get_children():
		c.queue_free()
	_over.visible = true
	var holder := Control.new()
	holder.anchor_top = 1.0
	holder.anchor_bottom = 1.0
	holder.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_over.add_child(holder)
	var p := _form_paper(holder, Rect2(50, -690, 620, 500))
	_label(p, "Returned patient", _heavy, 46, VIOLET, Rect2(36, 16, 560, 72))
	_rule(p, 90, 36, 584, VIOLET, 4)
	var rows := [
		["Name", "Biscuit"],
		["Stopped by", info.how],
		["Ran for", _number(info.metres) + " m"],
		["Fish eaten", _number(info.fish)],
		["Whisker dodges", _number(info.whiskers)],
	]
	for i in rows.size():
		var y := 98.0 + i * 54.0
		_label(p, rows[i][0], _form, 28, VIOLET, Rect2(36, y, 260, 52))
		_label(p, rows[i][1], _hand, 32, NIGHT, Rect2(280, y - 4, 304, 56))
		_rule(p, y + 50, 36, 584)
	_label(p, "Score", _heavy, 38, VIOLET, Rect2(36, 378, 200, 62))
	_label(p, "Best " + _number(info.best), _form, 26, VIOLET, Rect2(38, 430, 240, 44))
	_label(p, _number(info.score), _heavy, 72, NIGHT, Rect2(230, 380, 354, 100), HORIZONTAL_ALIGNMENT_RIGHT)

	var stamp := Label.new()
	stamp.text = "NEW BEST" if info.new_best else "CAUGHT"
	stamp.add_theme_font_override("font", _heavy)
	stamp.add_theme_font_size_override("font_size", 44)
	stamp.add_theme_color_override("font_color", STAMP)
	var sb := _box(Color(0, 0, 0, 0), 0.0, 8)
	sb.set_border_width_all(6)
	sb.border_color = STAMP
	sb.set_content_margin_all(12)
	sb.content_margin_left = 20
	sb.content_margin_right = 20
	stamp.add_theme_stylebox_override("normal", sb)
	stamp.mouse_filter = Control.MOUSE_FILTER_IGNORE
	p.add_child(stamp)
	stamp.reset_size()
	stamp.position = Vector2(600 - stamp.size.x, 226)
	stamp.pivot_offset = stamp.size * 0.5
	stamp.rotation = -0.2
	stamp.modulate.a = 0.0
	stamp.scale = Vector2(2.4, 2.4)

	var again := _button(holder, "Run again", Rect2(50, -156, 400, 112), TAPE, NIGHT, 48, again_pressed)
	_button(holder, "Clinic", Rect2(470, -156, 200, 112), COPY_WHITE, VIOLET, 32, home_pressed)

	holder.position.y += 760
	var t := holder.create_tween()
	t.tween_property(holder, "position:y", holder.position.y - 760, 0.38).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	t.tween_property(stamp, "modulate:a", 0.9, 0.04)
	t.parallel().tween_property(stamp, "scale", Vector2.ONE, 0.14).set_ease(Tween.EASE_IN)
	t.tween_interval(0.1)
	# A late jump press must not restart the game by accident.
	t.tween_callback(again.grab_focus)


# ---------------------------------------------------------------- switching

func show_title(best: int, sound: bool) -> void:
	_title.visible = true
	_hud.visible = false
	_over.visible = false
	_danger.visible = false
	_title_low.modulate.a = 1.0
	_best_label.text = "Best score  " + _number(best) if best > 0 else "First escape"
	set_sound(sound)
	for l in _letters:
		l.position = l.get_meta("home")
		l.scale = Vector2.ONE
		l.rotation = l.get_meta("turn")
		l.modulate.a = 1.0
	_title.find_child("Start", true, false).grab_focus()


## The title letters scatter when the escape begins.
func start_intro() -> void:
	_over.visible = false
	_hud.visible = false
	_danger.visible = false
	hint("")
	var had := get_viewport().gui_get_focus_owner()
	if had:
		had.release_focus()
	if not _title.visible:
		return
	var t := create_tween().set_parallel()
	t.tween_property(_title_low, "modulate:a", 0.0, 0.18)
	for i in _letters.size():
		var l := _letters[i]
		var away := Vector2((l.position.x - 330.0) * 1.6 + (i % 3 - 1) * 90.0, -620.0)
		t.tween_property(l, "position", l.position + away, 0.45).set_delay(i * 0.018).set_ease(Tween.EASE_IN).set_trans(Tween.TRANS_QUAD)
		t.tween_property(l, "rotation", l.rotation + (i % 5 - 2) * 0.6, 0.45).set_delay(i * 0.018)
	t.chain().tween_callback(func() -> void: _title.visible = false)


func show_hud() -> void:
	_title.visible = false
	_hud.visible = true
	set_score(0, 0)


func hide_hud() -> void:
	_hud.visible = false
	_danger.visible = false


func flash() -> void:
	_flash.color.a = 1.0
	_flash.create_tween().tween_property(_flash, "color:a", 0.0, 0.35)


func set_chaser(who: String) -> void:
	_chaser_button.text = "Chased by %s   (change)" % who


func set_sound(on: bool) -> void:
	for b in _sound_buttons:
		b.text = "Sound on" if on else "Sound off"


static func _number(n: int) -> String:
	var s := str(n)
	var out := ""
	for i in s.length():
		if i > 0 and (s.length() - i) % 3 == 0:
			out += ","
		out += s[i]
	return out
