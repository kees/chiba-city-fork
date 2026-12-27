# SPDX-License-Identifier: Apache-2.0
## Cyberspace: a 3D data landscape with a turn-based ICE encounter.
extends Node3D

const GRID_SHADER := preload("res://shaders/grid.gdshader")
const EDGE_SHADER := preload("res://shaders/edge_glow.gdshader")
const HALO_SHADER := preload("res://shaders/halo.gdshader")
const IceModel := preload("res://scripts/ice_model.gd")
const Backdrop := preload("res://scripts/cyber_backdrop.gd")
## The 3D world's resolution on a phone, as a fraction of the screen's.
const MOBILE_3D_SCALE := 0.6

const CYAN := Color(0.2, 0.85, 1.0)
const GOLD := Color(1.0, 0.7, 0.25)
const ICE_RED := Color(1.0, 0.15, 0.4)
## The ICE hovers here, low and a little left, between the camera and the
## data it guards.
const ICE_POS := Vector3(-2.2, 4.9, 1.0)
## The target data: a tall gold tower standing on the grid well behind the
## ICE and off to the right, so the two never merge into one shape.
const DATA_POS := Vector3(6.0, 0, -24)
const DATA_SIZE := Vector3(3.4, 16, 3.4)
## Programs without their own sound borrow one.
const SFX := {"HAMMER": "drill", "DECOY": "mirror", "WORM": "spike", "SCRUB": "ghost"}
## Programs that fire a beam at the ICE: color and width.
const BEAMS := {"DRILL": [Color("33d9ff"), 0.12], "SPIKE": [Color("ffb840"), 0.05],
	"HAMMER": [Color("33d9ff"), 0.2], "WORM": [Color(0.4, 1.0, 0.5), 0.04]}

var combat: Combat
## The ICE's color: red by default, or its "color" in data/ice.json. Its
## shell plates and the SHELL bar wear it.
var ice_color := ICE_RED
## The core's color, worn by the CORE bar: "core_color" in data/ice.json,
## or a near white tinted by the ICE's color.
var core_color := Color.WHITE
var camera: Camera3D
var ice: IceModel
var registry: MeshInstance3D
var _data_rings: Array[MeshInstance3D] = []
var _ring_speed := 1.0
var _ring_mat: StandardMaterial3D
var _beacon_mat: ShaderMaterial
var _data_label: Label3D
## The tower is dimmed while shell plates cover it: its brightness eases
## toward a level set by shell / max shell, and flares when the ICE dies.
var _data_glow := 0.3
var _data_target := 0.3
var _data_flare := 0.0
## Shell and core as shown so far while events play back (the rules have
## already moved on to the final numbers).
var _shown_shell := 0
var _shown_core := 0
var flash_rect: ColorRect
var events: Array = []
var busy := true

# HUD
var hud: CanvasLayer
var lbl_round: Label
var bar_trace: ProgressBar
var lbl_trace: Label
var bar_integrity: ProgressBar
var lbl_integrity: Label
var lbl_cycles: Label
var lbl_ward: Label
var bar_shell: ProgressBar
var bar_core: ProgressBar
var lbl_shell: Label
var lbl_core: Label
var lbl_intent: RichTextLabel
var lbl_status: Label
var log_box: VBoxContainer
var program_buttons := {}
var btn_end: Button
var btn_out: Button
var result_panel: PanelContainer
## The first run (the housing registry) teaches combat with hints.
var tutorial := false
var hint_panel: PanelContainer
var hint_label: Label
var tip_panel: PanelContainer
var tip_label: Label

var _cam_base := Vector3(0, 5.5, 19)
var _shake := 0.0
var _time := 0.0
var _intro_done := false
## The last turn ended itself because nothing could run (see _on_program).
var _auto_ended := false


func _ready() -> void:
	var target := Game.cyber_target if Game.cyber_target != "" else "housing_registry"
	combat = Combat.new(target, Game.run_deck(), Game.programs, Game.loadout)
	if combat.color != "":
		ice_color = Color(combat.color)
	var spec: Dictionary = Combat.ice_specs().get(combat.target_id, {})
	core_color = Color(spec["core_color"]) if spec.has("core_color") \
		else Color.from_hsv(fposmod(ice_color.h - 0.12, 1.0), minf(ice_color.s * 0.8, 0.65), 1.0)
	_shown_shell = combat.shell
	_shown_core = combat.core
	# The copy is named after the player, and knows the player's habits.
	combat.ice_name = combat.ice_name.replace("{copy}", Game.copy_name().to_upper())
	combat.habit = Game.favorite_program()
	# Hints teach whichever fight comes first (usually the housing registry,
	# but Juno's SUNNY job can be reached before it).
	tutorial = not Game.has_flag("combat_tutorial") and not Game.test_args.has("no_hints")
	combat.event.connect(func(kind, info): events.append([kind, info]))
	_build_world()
	_build_hud()
	_refresh()
	Audio.play_music("res://audio/music/cyberspace.ogg", 0.5)
	await _intro()
	busy = false
	_refresh()


# ------------------------------------------------------------------ world

func _build_world() -> void:
	var spec: Dictionary = Combat.ice_specs().get(combat.target_id, {})
	var theme := Backdrop.theme_for(spec)
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Backdrop.color(theme, "sky", Color(0.0, 0.008, 0.025))
	env.tonemap_mode = Environment.TONE_MAPPER_ACES
	env.glow_enabled = true
	env.glow_intensity = 1.1
	env.glow_bloom = 0.15
	env.glow_hdr_threshold = 0.7
	env.glow_blend_mode = Environment.GLOW_BLEND_MODE_ADDITIVE
	env.fog_enabled = true
	env.fog_light_color = Backdrop.color(theme, "fog", Color(0.02, 0.05, 0.12))
	env.fog_density = float(theme.get("fog_density", 0.012))
	var we := WorldEnvironment.new()
	we.environment = env
	add_child(we)
	# A phone cannot afford the desktop's 4x MSAA on the HDR frame the glow
	# needs, at its native resolution: that frame alone took over 100 MB,
	# and a phone ran at a frame a second and then crashed. It draws the 3D
	# world without MSAA and at a lower resolution, scaled up (the HUD stays
	# sharp). Only cyberspace draws 3D, so the setting can stay.
	if Game.mobile:
		get_viewport().msaa_3d = Viewport.MSAA_DISABLED
		get_viewport().scaling_3d_scale = MOBILE_3D_SCALE

	var floor_mesh := PlaneMesh.new()
	floor_mesh.size = Vector2(600, 600)
	var floor_mat := ShaderMaterial.new()
	floor_mat.shader = GRID_SHADER
	floor_mat.set_shader_parameter("line_color", Backdrop.color(theme, "grid", CYAN))
	floor_mat.set_shader_parameter("energy", float(theme.get("grid_energy", 1.0)))
	floor_mat.set_shader_parameter("cell", float(theme.get("grid_cell", 4.0)))
	var ground := MeshInstance3D.new()
	ground.mesh = floor_mesh
	ground.material_override = floor_mat
	add_child(ground)

	# The scenery: whose system this is, and where (data/cyber_themes.json).
	var backdrop := Backdrop.new()
	backdrop.target = DATA_POS
	add_child(backdrop)
	backdrop.build(theme, spec)

	# The target data, the prize: a gold tower behind the ICE, ringed and
	# crowned with a beacon.
	registry = _tower(DATA_POS + Vector3(0, DATA_SIZE.y / 2, 0), DATA_SIZE, GOLD, 3.0)
	(registry.material_override as ShaderMaterial).set_shader_parameter("fill", 0.03)
	var ring_mat := StandardMaterial3D.new()
	ring_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	ring_mat.albedo_color = GOLD * 2.4
	_ring_mat = ring_mat
	for i in 2:
		var torus := TorusMesh.new()
		torus.inner_radius = 3.0 + i * 0.5
		torus.outer_radius = 3.18 + i * 0.5
		torus.rings = 48
		torus.ring_segments = 6
		var ring := MeshInstance3D.new()
		ring.mesh = torus
		ring.material_override = ring_mat
		ring.position = DATA_POS + Vector3(0, DATA_SIZE.y - 1.2 - i * 1.6, 0)
		ring.rotation = Vector3(0.12 - i * 0.24, 0, 0.08)
		add_child(ring)
		_data_rings.append(ring)
	var beacon_mat := ShaderMaterial.new()
	beacon_mat.shader = HALO_SHADER
	beacon_mat.set_shader_parameter("color", GOLD)
	beacon_mat.set_shader_parameter("energy", 0.9)
	_beacon_mat = beacon_mat
	var beacon := MeshInstance3D.new()
	beacon.mesh = QuadMesh.new()
	beacon.material_override = beacon_mat
	beacon.position = DATA_POS + Vector3(0, DATA_SIZE.y + 0.2, 0)
	beacon.scale = Vector3.ONE * 7.0
	add_child(beacon)
	var label := Label3D.new()
	label.text = combat.target_name.to_upper()
	label.font = Game.FONT_HEAD
	label.font_size = 64
	label.pixel_size = 0.014
	label.modulate = GOLD
	label.outline_size = 0
	label.position = DATA_POS + Vector3(0, DATA_SIZE.y + 2.0, 0)
	label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	add_child(label)
	_data_label = label
	_data_target = _data_level(combat.shell, combat.max_shell)
	_data_glow = _data_target
	_light_data()

	# The ICE: a cage of shell plates around a core, tethered to the data.
	ice = IceModel.new()
	ice.position = ICE_POS
	add_child(ice)
	ice.setup(ice_color, core_color, clampi(combat.max_shell * 2, 14, 30))
	var top := DATA_POS.y + DATA_SIZE.y
	var front := DATA_POS.z + DATA_SIZE.z / 2
	# From the cage's right side, fanning out to the tower's near face.
	var left := DATA_POS.x - DATA_SIZE.x / 2
	ice.tether([Vector3(0.8, 2.8, -0.8), Vector3(2.4, 1.6, -0.9), Vector3(2.9, 0.0, -0.6),
			Vector3(2.4, -1.6, -0.9), Vector3(1.0, -2.7, -0.6)],
		[Vector3(DATA_POS.x, top - 0.4, front), Vector3(left, top - 3.0, front),
			Vector3(left, top - 7.0, front), Vector3(left, 3.0, front),
			Vector3(DATA_POS.x, 0.6, front)])

	# Rising data motes, kept ahead of the camera.
	var motes := CPUParticles3D.new()
	motes.amount = int(theme.get("mote_count", 300))
	motes.lifetime = 8.0
	motes.preprocess = 8.0
	motes.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	motes.emission_box_extents = Vector3(70, 0.5, 40)
	motes.direction = Vector3.UP
	motes.spread = 5
	motes.gravity = Vector3.ZERO
	var speed := float(theme.get("mote_speed", 2.0))
	motes.initial_velocity_min = speed * 0.5
	motes.initial_velocity_max = speed * 1.5
	var mote_mesh := BoxMesh.new()
	mote_mesh.size = Vector3(0.06, 0.5, 0.06)
	var mote_mat := StandardMaterial3D.new()
	mote_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mote_mat.albedo_color = Backdrop.color(theme, "motes", CYAN) * 2.0
	mote_mesh.material = mote_mat
	motes.mesh = mote_mesh
	motes.position = Vector3(0, 0, -45)
	add_child(motes)

	camera = Camera3D.new()
	camera.fov = 62
	camera.position = Vector3(0, 40, 60)
	add_child(camera)
	camera.look_at(Vector3(0, 6, 0))

	var layer := CanvasLayer.new()
	layer.layer = 5
	add_child(layer)
	flash_rect = ColorRect.new()
	flash_rect.color = Color(1, 0.1, 0.25, 0.0)
	flash_rect.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	flash_rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
	layer.add_child(flash_rect)


## How brightly the data shows through a shell: dim behind a full cage,
## fully lit once the shell is gone.
func _data_level(shell: int, max_shell: int) -> float:
	return lerpf(1.0, 0.25, clampf(float(shell) / maxf(max_shell, 1.0), 0.0, 1.0))


## Applies the tower's current brightness to the tower, rings, beacon,
## and label.
func _light_data() -> void:
	var glow := _data_glow + _data_flare
	var mat: ShaderMaterial = registry.material_override
	mat.set_shader_parameter("energy", 3.0 * glow)
	_ring_mat.albedo_color = GOLD * 2.4 * glow
	_beacon_mat.set_shader_parameter("energy", 0.9 * glow)
	# The name stays readable even while the data is covered.
	var c := GOLD * lerpf(0.6, 1.0, minf(glow, 1.0))
	_data_label.modulate = Color(c.r, c.g, c.b, 1.0)


func _tower(pos: Vector3, size: Vector3, color: Color, energy: float) -> MeshInstance3D:
	var mesh := BoxMesh.new()
	mesh.size = size
	var mat := ShaderMaterial.new()
	mat.shader = EDGE_SHADER
	mat.set_shader_parameter("color", color)
	mat.set_shader_parameter("half_size", size / 2)
	mat.set_shader_parameter("energy", energy)
	mat.set_shader_parameter("width", clampf(minf(size.x, size.z) * 0.03, 0.05, 0.15))
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	mi.material_override = mat
	mi.position = pos
	add_child(mi)
	return mi


func _intro() -> void:
	flash_rect.color = Color(1, 1, 1, 1)
	var tw := create_tween().set_parallel()
	tw.tween_property(flash_rect, "color:a", 0.0, 0.6)
	tw.tween_property(camera, "position", _cam_base, 2.4) \
		.set_trans(Tween.TRANS_EXPO).set_ease(Tween.EASE_OUT)
	tw.tween_property(camera, "fov", 52.0, 2.4)
	await get_tree().create_timer(2.5).timeout
	_intro_done = true
	_log("Connected. %s is guarded by %s." % [combat.target_name, combat.ice_name])


func _process(delta: float) -> void:
	_time += delta
	ice.position.y = ICE_POS.y + sin(_time * 0.7) * 0.12
	for i in _data_rings.size():
		_data_rings[i].rotate_y(delta * (0.3 - i * 0.5) * _ring_speed)
	_data_glow = move_toward(_data_glow, _data_target, delta * 1.2)
	_light_data()
	if _intro_done:
		var sway := Vector3(sin(_time * 0.4) * 0.4, sin(_time * 0.55) * 0.25, 0)
		var shake := Vector3(randf_range(-1, 1), randf_range(-1, 1), 0) * _shake
		camera.position = _cam_base + sway + shake
	camera.look_at(Vector3(0, 5.5, 0))
	_shake = maxf(_shake - delta * 2.0, 0.0)


# ------------------------------------------------------------------ HUD

func _label(text: String, size := 22, color := Game.COLOR_TEXT,
		font: Font = Game.FONT_MONO) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_override("font", font)
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", color)
	return l


func _bar(color: Color) -> ProgressBar:
	var b := ProgressBar.new()
	b.show_percentage = false
	b.custom_minimum_size = Vector2(320, 14)
	var bg := StyleBoxFlat.new()
	bg.bg_color = Color(color, 0.12)
	bg.border_color = Color(color, 0.5)
	bg.set_border_width_all(1)
	var fill := StyleBoxFlat.new()
	fill.bg_color = color
	b.add_theme_stylebox_override("background", bg)
	b.add_theme_stylebox_override("fill", fill)
	return b


## A HUD panel 150 px from the top, 40 px from the left or right edge,
## or, given a parent container, inside it, placed by the container.
func _panel(on_right: bool, parent: Control = null) -> VBoxContainer:
	var p := PanelContainer.new()
	if parent:
		parent.add_child(p)
	else:
		_place_top(p, on_right)
		hud.add_child(p)
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 6)
	p.add_child(v)
	return v


## Anchor a control 150 px from the top, 40 px from the left or right edge.
func _place_top(c: Control, on_right: bool) -> void:
	if on_right:
		c.set_anchors_preset(Control.PRESET_TOP_RIGHT)
		c.grow_horizontal = Control.GROW_DIRECTION_BEGIN
		c.offset_left = -40
		c.offset_right = -40
	else:
		c.set_anchors_preset(Control.PRESET_TOP_LEFT)
		c.offset_left = 40
		c.offset_right = 40
	c.offset_top = 150
	c.offset_bottom = 150


func _build_hud() -> void:
	hud = CanvasLayer.new()
	add_child(hud)
	var root := Control.new()
	root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	hud.add_child(root)

	# Top bar
	var top := HBoxContainer.new()
	top.set_anchors_preset(Control.PRESET_TOP_WIDE)
	top.offset_left = 40
	top.offset_right = -40
	top.offset_top = 24
	root.add_child(top)
	var title := _label("JACKED IN  //  %s" % combat.target_name.to_upper(), 24,
		Game.COLOR_CYAN, Game.FONT_HEAD)
	title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	top.add_child(title)
	lbl_round = _label("", 22, Game.COLOR_DIM)
	top.add_child(lbl_round)

	# Trace, centered under the top bar
	var trace_box := VBoxContainer.new()
	trace_box.set_anchors_preset(Control.PRESET_CENTER_TOP)
	trace_box.offset_left = -260
	trace_box.offset_right = 260
	trace_box.offset_top = 22
	root.add_child(trace_box)
	lbl_trace = _label("", 20, Game.COLOR_DIM)
	lbl_trace.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	trace_box.add_child(lbl_trace)
	bar_trace = _bar(Color(1.0, 0.25, 0.3))
	bar_trace.custom_minimum_size = Vector2(520, 8)
	trace_box.add_child(bar_trace)

	# Tutorial hints, under the trace meter.
	hint_panel = PanelContainer.new()
	hint_panel.set_anchors_preset(Control.PRESET_CENTER_TOP)
	hint_panel.grow_horizontal = Control.GROW_DIRECTION_BOTH
	hint_panel.offset_top = 84
	var hsb := StyleBoxFlat.new()
	hsb.bg_color = Color(0.03, 0.03, 0.02, 0.88)
	hsb.border_color = Game.COLOR_GOLD
	hsb.set_border_width_all(1)
	hsb.content_margin_left = 22
	hsb.content_margin_right = 22
	hsb.content_margin_top = 10
	hsb.content_margin_bottom = 10
	hint_panel.add_theme_stylebox_override("panel", hsb)
	hint_label = _label("", 22, Game.COLOR_GOLD, Game.FONT_BODY)
	hint_label.custom_minimum_size = Vector2(760, 0)
	hint_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	hint_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	hint_panel.add_child(hint_label)
	hint_panel.visible = false
	root.add_child(hint_panel)

	# A program's description, over its button, after a long press on a
	# phone (the desktop shows it as the button's tooltip).
	tip_panel = PanelContainer.new()
	var tsb: StyleBoxFlat = hsb.duplicate()
	tsb.border_color = Game.COLOR_CYAN
	tip_panel.add_theme_stylebox_override("panel", tsb)
	tip_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	tip_label = _label("", 22, Game.COLOR_TEXT, Game.FONT_BODY)
	tip_label.custom_minimum_size = Vector2(Game.fs(560), 0)
	tip_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	tip_panel.add_child(tip_label)
	tip_panel.visible = false
	root.add_child(tip_panel)
	if Game.mobile:
		Game.long_pressed.connect(_on_long_press)

	# Deck (left), with JACK OUT under it.
	var left := VBoxContainer.new()
	left.add_theme_constant_override("separation", 10)
	_place_top(left, false)
	hud.add_child(left)
	var deck := _panel(false, left)
	var who := HBoxContainer.new()
	who.add_theme_constant_override("separation", 14)
	deck.add_child(who)
	who.add_child(Game.framed_portrait(Game.portrait_path(), Vector2(56, 70)))
	var names := VBoxContainer.new()
	who.add_child(names)
	names.add_child(_label(str(Game.deck.get("name", "YOUR DECK")), 22, Game.COLOR_CYAN,
		Game.FONT_HEAD))
	names.add_child(_label(Game.player_name.to_upper(), 18, Game.COLOR_DIM))
	lbl_integrity = _label("")
	deck.add_child(lbl_integrity)
	bar_integrity = _bar(Game.COLOR_CYAN)
	deck.add_child(bar_integrity)
	lbl_cycles = _label("", 26, Game.COLOR_GOLD)
	deck.add_child(lbl_cycles)
	lbl_ward = _label("", 20, Game.COLOR_DIM)
	deck.add_child(lbl_ward)

	# ICE (right)
	var ice_box := _panel(true)
	ice_box.custom_minimum_size = Vector2(Game.fs(380), 0)
	ice_box.add_child(_label(combat.ice_name, 22, ice_color, Game.FONT_HEAD))
	# The bars wear the colors of the shapes they measure: the shell
	# plates and the core.
	lbl_shell = _label("", 22, ice_color.lerp(Game.COLOR_TEXT, 0.35))
	ice_box.add_child(lbl_shell)
	bar_shell = _bar(ice_color)
	ice_box.add_child(bar_shell)
	lbl_core = _label("", 22, core_color.lerp(Game.COLOR_TEXT, 0.35))
	ice_box.add_child(lbl_core)
	bar_core = _bar(core_color)
	ice_box.add_child(bar_core)
	lbl_status = _label("", 20, Game.COLOR_GOLD)
	ice_box.add_child(lbl_status)
	lbl_intent = RichTextLabel.new()
	lbl_intent.bbcode_enabled = true
	lbl_intent.fit_content = true
	lbl_intent.custom_minimum_size = Vector2(Game.fs(380), 0)
	lbl_intent.add_theme_font_override("normal_font", Game.FONT_MONO)
	lbl_intent.add_theme_font_size_override("normal_font_size", 21)
	ice_box.add_child(lbl_intent)

	# Event log (bottom left, above the programs)
	log_box = VBoxContainer.new()
	log_box.set_anchors_preset(Control.PRESET_BOTTOM_LEFT)
	log_box.offset_left = 40
	log_box.offset_top = -330
	log_box.offset_bottom = -200
	log_box.grow_vertical = Control.GROW_DIRECTION_BEGIN
	root.add_child(log_box)

	# Programs (bottom)
	var bottom := HBoxContainer.new()
	bottom.set_anchors_preset(Control.PRESET_BOTTOM_WIDE)
	bottom.offset_left = 40
	bottom.offset_right = -40
	bottom.offset_top = -170
	bottom.offset_bottom = -40
	bottom.add_theme_constant_override("separation", 12)
	root.add_child(bottom)
	var width := 190 if combat.loadout.size() <= 6 else 150
	for p in combat.loadout:
		var b := Button.new()
		b.custom_minimum_size = Vector2(width, 120)
		if Game.mobile:
			# A phone has no hover: a long press shows the tip (_on_long_press)
			# and its release does not run the program.
			b.pressed.connect(func():
				if not Game.gesture():
					_on_program(p))
		else:
			b.tooltip_text = combat.desc(p)
			b.pressed.connect(_on_program.bind(p))
		b.mouse_entered.connect(func(): Audio.play_sfx("hover"))
		bottom.add_child(b)
		program_buttons[p] = b
	var spacer := Control.new()
	spacer.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	bottom.add_child(spacer)
	# END TURN at the row's end, the size of a program.
	btn_end = Button.new()
	btn_end.text = "END TURN"
	btn_end.custom_minimum_size = Vector2(width, 120)
	btn_end.pressed.connect(_on_end_turn)
	btn_end.mouse_entered.connect(func(): Audio.play_sfx("hover"))
	bottom.add_child(btn_end)
	# Under the deck; the red accent marks the way out, the one move that
	# ends the run.
	btn_out = Button.new()
	btn_out.text = "JACK OUT"
	btn_out.custom_minimum_size = Vector2(0, 44)
	btn_out.add_theme_font_size_override("font_size", 18)
	btn_out.add_theme_stylebox_override("normal",
		_accent_box(Color(0.25, 0.03, 0.1, 0.95), Game.COLOR_ACCENT))
	btn_out.pressed.connect(_on_jack_out)
	left.add_child(btn_out)


func _accent_box(bg: Color, border: Color) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = bg
	sb.border_color = border
	sb.set_border_width_all(2)
	sb.set_corner_radius_all(2)
	return sb


func _refresh() -> void:
	var c := combat
	lbl_round.text = "ROUND %d" % c.round_number
	# How fast the trace climbs on its own, so the turns left can be read.
	lbl_trace.text = "TRACE  %d%%" % c.trace
	if c.trace_per_round > 0 and not c.over:
		lbl_trace.text += "  (+%d / round)" % c.trace_per_round
	bar_trace.value = c.trace
	lbl_integrity.text = "INTEGRITY  %d / %d" % [c.integrity, c.max_integrity]
	bar_integrity.max_value = c.max_integrity
	bar_integrity.value = c.integrity
	lbl_cycles.text = "CYCLES  " + "\u25c6".repeat(c.cycles) \
		+ "\u25c7".repeat(c.max_cycles - c.cycles)
	lbl_ward.text = "WARD  %d" % c.ward if c.ward > 0 else " "
	lbl_shell.text = "SHELL  %d / %d" % [c.shell, c.max_shell]
	bar_shell.max_value = c.max_shell
	bar_shell.value = c.shell
	lbl_core.text = "CORE  %d / %d" % [c.core, c.max_core]
	bar_core.max_value = c.max_core
	bar_core.value = c.core
	var status := []
	if c.exposed():
		status.append("EXPOSED")
	if c.worm_turns > 0:
		status.append("WORM x%d" % c.worm_turns)
	if c.decoy:
		status.append("DECOY READY")
	lbl_status.text = "  ".join(status) if not status.is_empty() else " "
	# The core runs hot when a telegraphed attack is coming (once read).
	ice.threat = c.revealed and not c.over and int(c.intent().get("damage", 0)) > 0
	ice.exposed = c.exposed() and not c.over
	if c.revealed:
		lbl_intent.text = "[color=#8b9bab]NEXT:[/color] [color=#ff6b8f]%s[/color]\n[color=#8b9bab]THEN: %s[/color]" \
			% [c.intent()["desc"], c.intent(1)["desc"]]
	else:
		lbl_intent.text = "[color=#8b9bab]NEXT: [color=#ff6b8f]??? [/color]\nRun PROBE to read its intent.[/color]"
	for p in program_buttons:
		var b: Button = program_buttons[p]
		# Seized programs leave the bar until RECLAIM brings them back.
		b.visible = p in c.loadout
		if not b.visible:
			continue
		var cost := "\u25c6".repeat(c.cost(p))
		var extra := ""
		if c.charges.has(p):
			extra = "  x%d" % c.charges[p]
		if p == c.locked:
			extra = "  LOCKED"
		var on := c.active(p) and not c.over
		if on:
			extra += "  ACTIVE"
		b.text = "%s\n%s%s" % [Combat.display_name(p, c.levels[p]), cost, extra]
		# While PROBE's exposure lasts, a hit deals half again what its
		# description says: show what this one would deal.
		var hit := c.hit_now(p) if c.exposed() and not c.over else 0
		if hit > 0:
			b.text += "\n%d DMG" % hit
		if not Game.mobile:
			b.tooltip_text = _tip(p)
		b.disabled = busy or not c.can_run(p)
		_mark_active(b, on)
	btn_end.disabled = busy or c.over
	btn_out.disabled = busy or (c.retained and not c.over)
	btn_out.text = "ON HOLD" if c.retained and not c.over else "JACK OUT"
	_update_hint()


## A program's description, and while the ICE is exposed what its hit
## would deal now.
func _tip(p: String) -> String:
	var hit := combat.hit_now(p) if combat.exposed() and not combat.over else 0
	if hit > 0:
		return "%s\nExposed: deals %d now (+50%%)." % [combat.desc(p), hit]
	return combat.desc(p)


## A program whose lasting effect is in play (Combat.active) wears a cyan
## border in every state, disabled included.
func _mark_active(b: Button, on: bool) -> void:
	for state in ["normal", "hover", "pressed", "disabled", "focus"]:
		b.remove_theme_stylebox_override(state)
		if not on:
			continue
		var sb := b.get_theme_stylebox(state)
		if sb is StyleBoxFlat:
			sb = sb.duplicate()
			sb.border_color = Game.COLOR_CYAN
			sb.set_border_width_all(3)
			b.add_theme_stylebox_override(state, sb)


## On a phone, a long press on a program shows what it does over its
## button, until the next touch.
func _on_long_press() -> void:
	for p in program_buttons:
		var b: Button = program_buttons[p]
		if not b.visible or not b.get_global_rect().has_point(Game.touch_start()):
			continue
		Audio.play_sfx("hover")
		tip_label.text = "%s\n%s" % [Combat.display_name(p, combat.levels[p]), _tip(p)]
		tip_panel.visible = true
		tip_panel.reset_size()
		tip_panel.size = tip_panel.get_combined_minimum_size()
		var r := b.get_global_rect()
		var room := get_viewport().get_visible_rect().size
		tip_panel.global_position = Vector2(
			clampf(r.get_center().x - tip_panel.size.x / 2, 20, room.x - tip_panel.size.x - 20),
			r.position.y - tip_panel.size.y - 12)
		return


func _input(event: InputEvent) -> void:
	if tip_panel and tip_panel.visible and event is InputEventMouseButton and event.pressed:
		tip_panel.visible = false


## The tutorial's advice for the current state of the first fight.
func _update_hint() -> void:
	if not tutorial or not _intro_done:
		hint_panel.visible = false
		return
	var c := combat
	var text := ""
	var can_run_any := c.loadout.any(func(p): return c.can_run(p))
	if c.over:
		text = ""
	elif not can_run_any:
		text = "Out of cycles: the turn ends, and the ICE does what it telegraphed."
	elif c.round_number == 1 and not c.revealed:
		text = "The ICE's next move is hidden. Run PROBE (one cycle) to read it. " \
			+ "PROBE also exposes the ICE: +50% damage until the end of your next turn."
	elif c.round_number == 1:
		text = "You have three cycles a turn. DRILL (two) hits the shell first. " \
			+ "SPIKE (one) is weak against shell and strong against the core."
	elif c.round_number == 2:
		text = "TRACE, at the top, rises every round. At 100% the run fails. " \
			+ "MIRROR blocks damage, PATCH heals, and GHOST cuts the trace."
	elif c.round_number == 3 and c.locked != "":
		text = "LOCK disabled %s for this turn. Work with what's left." % c.locked
	elif c.shell == 0 and c.core <= 10:
		text = "Break the core while the ICE is exposed, and you pull one of its " \
			+ "programs for your own deck."
	hint_label.text = text
	hint_panel.visible = text != ""


func _log(text: String, color := Game.COLOR_DIM) -> void:
	var l := _label(text, 20, color)
	log_box.add_child(l)
	while log_box.get_child_count() > 5:
		log_box.get_child(0).free()
	for i in log_box.get_child_count():
		log_box.get_child(i).modulate.a = 0.4 + 0.6 * float(i + 1) / log_box.get_child_count()


# ------------------------------------------------------------------ actions

func _on_program(p: String) -> void:
	if busy:
		return
	busy = true
	_auto_ended = false
	_refresh()
	combat.run(p)
	await _play_events()
	busy = false
	_refresh()
	if combat.over:
		await _finish()
	elif not combat.loadout.any(func(id): return combat.can_run(id)):
		# Nothing left to run this turn (zero-cost programs and cycle
		# refunds count), so END TURN would be the only move: make it.
		# A beat first, so the last program's result registers.
		busy = true
		_log("Out of moves this turn.")
		await get_tree().create_timer(0.6).timeout
		busy = false
		_auto_ended = true
		await _on_end_turn()
	else:
		# Free programs (OVERCLOCK, ECHO) keep the turn open at zero
		# cycles, so say so: otherwise the turn seems stuck.
		var free: Array = combat.loadout.filter(func(id): return combat.can_run(id))
		if free.all(func(id): return combat.cost(id) == 0):
			_log("Out of cycles. %s still free to run, or END TURN."
				% (" and ".join(free) + (" is" if free.size() == 1 else " are")))


func _on_end_turn() -> void:
	if busy or combat.over:
		return
	busy = true
	Audio.play_sfx("click")
	_refresh()
	combat.end_turn()
	await _play_events()
	busy = false
	_refresh()
	if combat.over:
		await _finish()


func _on_jack_out() -> void:
	if busy:
		return
	busy = true
	Audio.play_sfx("jack_out")
	await _fade_out()
	Game.jack_out(combat.won, combat.pulled, combat.skimmed, combat.trace >= 100,
		combat.integrity == 0)


func _beam(color: Color, width := 0.08) -> void:
	var from := camera.global_position + camera.global_basis * Vector3(0.6, -0.8, -1.5)
	var to := ice.aim_point()
	var mesh := CylinderMesh.new()
	mesh.top_radius = width
	mesh.bottom_radius = width
	mesh.height = from.distance_to(to)
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.albedo_color = color * 3.0
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mesh.material = mat
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	add_child(mi)
	mi.global_position = (from + to) / 2
	mi.look_at(to, Vector3.UP)
	mi.rotate_object_local(Vector3.RIGHT, PI / 2)
	var tw := create_tween()
	tw.tween_property(mat, "albedo_color:a", 0.0, 0.45)
	tw.tween_callback(mi.queue_free)


func _float_text(text: String, color: Color) -> void:
	var l := Label3D.new()
	l.text = text
	l.font = Game.FONT_HEAD
	l.font_size = 120
	l.pixel_size = 0.012
	l.modulate = color
	l.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	l.no_depth_test = true
	l.position = ice.position + Vector3(randf_range(-1.5, 1.5), 2.0, 4.5)
	add_child(l)
	var tw := create_tween().set_parallel()
	tw.tween_property(l, "position:y", l.position.y + 2.5, 1.0)
	tw.tween_property(l, "modulate:a", 0.0, 1.0).set_delay(0.3)
	tw.chain().tween_callback(l.queue_free)


func _ice_flash() -> void:
	ice.flash_shell()


## Brings the ICE model in line with the shell and core shown so far.
func _show_ice() -> void:
	ice.set_shell(_shown_shell, combat.max_shell)
	ice.set_core(_shown_core, combat.max_core)
	_data_target = _data_level(_shown_shell, combat.max_shell)


func _screen_flash(color: Color, alpha := 0.35) -> void:
	flash_rect.color = Color(color, alpha)
	create_tween().tween_property(flash_rect, "color:a", 0.0, 0.4)


func _play_events() -> void:
	while not events.is_empty():
		var e: Array = events.pop_front()
		var kind: String = e[0]
		var info: Dictionary = e[1]
		match kind:
			"program":
				var p: String = info["name"]
				Game.program_use[p] = int(Game.program_use.get(p, 0)) + 1
				Audio.play_sfx(SFX.get(p, p.to_lower()))
				_log("> run %s" % Combat.display_name(p, combat.levels[p]), Game.COLOR_CYAN)
				if BEAMS.has(p):
					_beam(BEAMS[p][0], BEAMS[p][1])
					await get_tree().create_timer(0.15).timeout
				elif p in ["MIRROR", "DECOY"]:
					_screen_flash(Game.COLOR_CYAN, 0.15)
				elif p == "PATCH":
					_screen_flash(Color(0.3, 1.0, 0.6), 0.15)
				elif p in ["GHOST", "SCRUB"]:
					_screen_flash(Color(0.6, 0.6, 1.0), 0.12)
			"deflect_set":
				_log("Run something cheap first.", Color(1.0, 0.45, 0.6))
			"deflected":
				_log("Deflected. %s does nothing." % info["name"], Color(1.0, 0.45, 0.6))
				_ice_flash()
			"retained":
				_log("Please hold. Your call is important to us. JACK OUT disabled.",
					Color(1.0, 0.45, 0.6))
			"released":
				_log("Unsubscribed. JACK OUT is available.", Game.COLOR_CYAN)
			"read_you":
				_log("It reads you. Its next hit does +50%.", Color(1.0, 0.45, 0.6))
			"countered":
				_log("It knows you lean on %s. Locked for %d turns." % [info["name"],
					info["turns"]], Color(1.0, 0.45, 0.6))
			"mimic":
				if info["name"] == "":
					_log("ESCALATION has nothing of yours to copy.", Game.COLOR_DIM)
				else:
					_log("ESCALATION copies %s: %s." % [info["name"], info["effect"]],
						Color(1.0, 0.45, 0.6))
			"echo":
				_log("ECHO runs %s again." % info["name"], Game.COLOR_CYAN)
			"seized":
				_log("%s repossessed for the rest of the run." % info["name"],
					Color(1.0, 0.45, 0.6))
				_screen_flash(Color(0.2, 0.9, 0.8), 0.2)
			"reclaimed":
				_log("RECLAIM takes back %s." % info["name"], Game.COLOR_CYAN)
			"skimmed":
				_log("Skimmed \u00a5%d." % info["amount"], Game.COLOR_GOLD)
			"unlocked":
				_log("%s is unlocked." % info["name"], Game.COLOR_CYAN)
			"quiz_pass":
				_log("Correct answer: %s. The EXAMINER marks itself down." % info["name"],
					Game.COLOR_CYAN)
				_ice_flash()
			"quiz_fail":
				_log("No %s this turn. Wrong answer: trace +%d." % [info["name"], info["amount"]],
					Color(1.0, 0.45, 0.45))
			"reflect_ready":
				_log("REDIRECT armed.", Game.COLOR_CYAN)
			"reflected":
				_log("REDIRECT turns %d damage back on the ICE." % info["amount"],
					Game.COLOR_CYAN)
				_ice_flash()
			"ice_heal":
				_log("The ICE restores %d core." % info["amount"], Color(1.0, 0.45, 0.6))
				_shown_core = mini(_shown_core + int(info["amount"]), combat.max_core)
				_show_ice()
			"pulled":
				_log("Pulled %s from the wreckage." % info["name"], Game.COLOR_CYAN)
			"stun":
				_log("The ICE is frozen.", Game.COLOR_CYAN)
			"stunned":
				_log("%s tries to %s and can't move." % [combat.ice_name,
					str(info["kind"]).to_lower()], Game.COLOR_CYAN)
				await get_tree().create_timer(0.3).timeout
			"no_effect":
				_log("No shell left for %s to break." % info["name"])
			"worm":
				_log("Worm planted for %d turns." % info["turns"], Color(0.4, 1.0, 0.5))
			"worm_tick":
				_log("The worm eats into the core.", Color(0.4, 1.0, 0.5))
				await get_tree().create_timer(0.2).timeout
			"decoyed":
				Audio.play_sfx("mirror", 0.6)
				_log("The decoy takes %d for you." % info["amount"], Game.COLOR_CYAN)
			"trace_up":
				_log("Trace +%d." % info["amount"], Color(1.0, 0.45, 0.45))
			"exposed":
				_log("ICE exposed. Intents decoded.", Game.COLOR_GOLD)
				if combat.pull != "" and not combat.pull in combat.owned_ids:
					_log("Its code is readable: break its core while exposed to copy %s."
						% combat.pull, Game.COLOR_CYAN)
				ice.exposed = true
			"shell_hit":
				_shown_shell = maxi(_shown_shell - int(info["amount"]), 0)
				_show_ice()
				_ice_flash()
				_float_text("-%d" % info["amount"], ice_color.lerp(Color.WHITE, 0.4))
			"shell_break":
				Audio.play_sfx("shell_break")
				_log("Shell breached.", Game.COLOR_GOLD)
			"core_hit":
				_shown_core = maxi(_shown_core - int(info["amount"]), 0)
				_show_ice()
				ice.hit_core()
				_float_text("-%d" % info["amount"], core_color)
			"ice_down":
				Audio.play_sfx("ice_die")
				ice.die()
				# The prize, unguarded: the data flares and its rings spin up.
				_data_target = 1.0
				var tw := create_tween()
				tw.tween_property(self, "_data_flare", 1.4, 0.4)
				tw.tween_property(self, "_data_flare", 0.35, 0.8)
				create_tween().tween_property(self, "_ring_speed", 4.0, 1.2)
				_log("%s is down." % combat.ice_name, Game.COLOR_GOLD)
				await get_tree().create_timer(1.2).timeout
			"ice_act":
				await get_tree().create_timer(0.35).timeout
				_log("%s: %s" % [combat.ice_name, info["desc"]], Color(1.0, 0.45, 0.6))
				var tw := create_tween()
				tw.tween_property(ice, "scale", Vector3.ONE * 1.15, 0.12)
				tw.tween_property(ice, "scale", Vector3.ONE, 0.25)
				if info.has("shell"):
					Audio.play_sfx("mirror", 0.6)
					_shown_shell = mini(_shown_shell + int(info["shell"]), combat.max_shell)
					_show_ice()
					_ice_flash()
			"player_hit":
				if info["amount"] > 0:
					Audio.play_sfx("ice_hit")
					_screen_flash(Color(1, 0.1, 0.25), 0.4)
					_shake = 0.6
				if info["blocked"] > 0:
					_log("Ward absorbed %d." % info["blocked"])
				await get_tree().create_timer(0.4).timeout
			"locked":
				var turns: int = info.get("turns", 1)
				_log("%s is locked for %s." % [info["name"],
					"a turn" if turns == 1 else "%d turns" % turns], Color(1.0, 0.45, 0.6))
			"trace_warn":
				Audio.play_sfx("trace_warn")
				_log("Trace above 70%.", Color(1.0, 0.3, 0.3))
			"flatline":
				_log("Integrity lost.", Color(1.0, 0.3, 0.3))
			"traced":
				_log("You've been traced.", Color(1.0, 0.3, 0.3))
		_refresh()
	# Settle on the rules' numbers (the copy's MIMIC can add shell or core
	# without an event of its own).
	_shown_shell = combat.shell
	_shown_core = combat.core
	if not combat.won:
		_show_ice()


func _finish() -> void:
	busy = true
	_refresh()
	await get_tree().create_timer(0.6).timeout
	result_panel = PanelContainer.new()
	result_panel.set_anchors_preset(Control.PRESET_CENTER)
	result_panel.grow_horizontal = Control.GROW_DIRECTION_BOTH
	result_panel.grow_vertical = Control.GROW_DIRECTION_BOTH
	var sb: StyleBoxFlat = Game.theme.get_stylebox("panel", "PanelContainer").duplicate()
	sb.bg_color = Color(0.02, 0.025, 0.04, 0.96)
	sb.border_color = Game.COLOR_GOLD if combat.won else Color(1.0, 0.3, 0.3)
	sb.content_margin_left = 64
	sb.content_margin_right = 64
	sb.content_margin_top = 36
	sb.content_margin_bottom = 36
	result_panel.add_theme_stylebox_override("panel", sb)
	hud.add_child(result_panel)
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 16)
	v.alignment = BoxContainer.ALIGNMENT_CENTER
	result_panel.add_child(v)
	var head: Label
	var body: Label
	var button := Button.new()
	button.custom_minimum_size = Vector2(360, 64)
	# The win as the story stands, before the jack-out applies it.
	var w := Game.win_spec(combat.target_id)
	if combat.won:
		Audio.play_sfx("win")
		head = _label("ICE DOWN", 52, Game.COLOR_GOLD, Game.FONT_HEAD)
		body = _label(str(w.get("body", "%s is open." % combat.target_name)) \
			.replace("{copy}", Game.copy_name()) \
			.replace("{money}", str(int(w.get("money", 0)))), 24)
		button.text = w.get("button", "JACK OUT")
	else:
		Audio.play_sfx("lose")
		var traced := combat.trace >= 100
		head = _label("TRACED" if traced else "FLATLINED", 52, Color(1.0, 0.3, 0.3),
			Game.FONT_HEAD)
		body = _label("%s dumps you back into your skull." % combat.ice_name if not traced \
			else "Somewhere, a SUNNY-brand terminal logs your location.", 24)
		button.text = "JACK OUT"
	head.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	body.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	v.add_child(head)
	if combat.won and w.get("show_copy", false):
		# The holder of record, as the registry sees them: you, but not.
		var row := HBoxContainer.new()
		row.alignment = BoxContainer.ALIGNMENT_CENTER
		row.add_theme_constant_override("separation", 24)
		var face := Game.framed_portrait(Game.portrait_path(), Vector2(120, 150),
			Color(0.55, 0.95, 1.0))
		face.get_child(0).material = Game.copy_material()
		row.add_child(face)
		row.add_child(body)
		v.add_child(row)
	else:
		v.add_child(body)
	if combat.pulled != "":
		var pulled := _label("You pulled %s from the wreckage. It is yours now." % combat.pulled,
			22, Game.COLOR_CYAN)
		pulled.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		v.add_child(pulled)
	v.add_child(button)
	var next: String = Combat.ice_specs().get(combat.target_id, {}).get("next", "")
	button.pressed.connect(func():
		await _fade_out()
		if combat.won and next != "":
			# A chained run: straight on to the next node, integrity kept.
			Game.chain_to(next, combat.integrity, combat.pulled, combat.skimmed)
		else:
			Audio.play_sfx("jack_out")
			Game.jack_out(combat.won, combat.pulled, combat.skimmed, combat.trace >= 100,
				combat.integrity == 0))


func _fade_out() -> void:
	flash_rect.color = Color(0, 0, 0, 0)
	var tw := create_tween()
	tw.tween_property(flash_rect, "color:a", 1.0, 0.8)
	await tw.finished


func pausable() -> bool:
	return true


# ------------------------------------------------------------------ testing

## "play:PROBE,DRILL,END,..." runs programs and ends turns without waiting
## for input, for automated screenshots.
func test_action(action: String) -> void:
	var parts := action.split(":", true, 1)
	if parts[0] == "perf":
		# What a frame costs: draw calls, objects, primitives, video memory.
		for i in 30:
			await get_tree().process_frame
		print("perf draw_calls=%d objects=%d primitives=%d video_mem_mb=%.0f texture_mem_mb=%.0f fps=%.1f" % [
			Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME),
			Performance.get_monitor(Performance.RENDER_TOTAL_OBJECTS_IN_FRAME),
			Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME),
			Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED) / 1048576.0,
			Performance.get_monitor(Performance.RENDER_TEXTURE_MEM_USED) / 1048576.0,
			Performance.get_monitor(Performance.TIME_FPS)])
		return
	if parts[0] == "hold":
		# hold:PROGRAM presses its button, holds past a long press, and lifts;
		# on a phone that shows the tip and runs nothing.
		while busy or not _intro_done:
			await get_tree().process_frame
		var at: Vector2 = program_buttons[parts[1]].get_global_rect().get_center()
		var cycles := combat.cycles
		var down := InputEventMouseButton.new()
		down.button_index = MOUSE_BUTTON_LEFT
		down.pressed = true
		down.position = at
		down.global_position = at
		Input.parse_input_event(down)
		await get_tree().create_timer(Game.LONG_PRESS + 0.2).timeout
		var up := down.duplicate()
		up.pressed = false
		Input.parse_input_event(up)
		await get_tree().create_timer(0.2).timeout
		print("hold %s: tip %s, cycles %d -> %d" % [parts[1],
			"shown" if tip_panel.visible else "hidden", cycles, combat.cycles])
		return
	if parts[0] == "win":
		# The ICE breaks at once (unexposed, so it yields nothing): the win
		# panel as the story stands, for checking a fight's win variants.
		while busy or not _intro_done:
			await get_tree().process_frame
		combat._damage_ice(combat.shell + combat.core)
		await _finish()
		return
	if parts[0] != "play":
		return
	while busy and not combat.over:
		await get_tree().process_frame
	for step in parts[1].split(",", false):
		if combat.over:
			break
		if step == "END":
			# A turn that ran out of moves has already ended itself.
			if _auto_ended:
				_auto_ended = false
				continue
			await _on_end_turn()
		else:
			await _on_program(step)
