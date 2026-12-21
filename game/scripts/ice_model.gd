# SPDX-License-Identifier: Apache-2.0
## The ICE as the player sees it in cyberspace: a faceted core that pulses
## like a heart, inside a cage of hexagonal shell plates, tethered to the
## data it guards. Plates standing follow the shell, and the core's size
## and glow follow the core; cyberspace.gd drives both from combat events.
extends Node3D

const PLATE_SHADER := preload("res://shaders/ice_plate.gdshader")
const CORE_SHADER := preload("res://shaders/ice_core.gdshader")
const HALO_SHADER := preload("res://shaders/halo.gdshader")
const TETHER_SHADER := preload("res://shaders/tether.gdshader")

## The cage's radius; the core sits at its center.
const RADIUS := 2.8
const PLATE_THICKNESS := 0.14
const GOLDEN_ANGLE := 2.39996323

var shell_color := Color(1.0, 0.15, 0.4)
var core_color := Color(1.0, 0.85, 0.9)
## Set while the telegraphed intent is an attack the player can see.
var threat := false
var exposed := false

var cage: MultiMeshInstance3D
var core: MeshInstance3D
var halo: MeshInstance3D
var tethers: MultiMeshInstance3D

var _plate_mat: ShaderMaterial
var _core_mat: ShaderMaterial
var _halo_mat: ShaderMaterial
var _tether_mat: ShaderMaterial
var _normals: Array[Vector3] = []
var _rolls: Array[float] = []
var _plate_radius := 1.0
## Per plate: current scale (0 is gone), wanted scale, outward push, flash.
var _scale := PackedFloat32Array()
var _want := PackedFloat32Array()
var _push := PackedFloat32Array()
var _flash := PackedFloat32Array()
var _plates_dirty := true

var _core_frac := 1.0
var _core_shown := 1.0
var _phase := 0.0
var _kick := 0.0
var _core_flash := 0.0
var _shell_flash := 0.0
var _heat := 0.0
var _dying := false
var _death := 0.0


## plate_count plates make up a full shell.
func setup(shell: Color, heart: Color, plate_count: int) -> void:
	shell_color = shell
	core_color = heart
	var n := maxi(plate_count, 4)
	# Fibonacci sphere: evenly spread plate directions.
	for i in n:
		var y := 1.0 - 2.0 * (i + 0.5) / n
		var r := sqrt(1.0 - y * y)
		var phi := i * GOLDEN_ANGLE
		_normals.append(Vector3(cos(phi) * r, y, sin(phi) * r))
		_rolls.append(fmod(i * 0.7, TAU / 6.0))
	_plate_radius = 0.44 * RADIUS * sqrt(4.0 * PI / n)
	_scale.resize(n)
	_want.resize(n)
	_push.resize(n)
	_flash.resize(n)
	for i in n:
		_scale[i] = 1.0
		_want[i] = 1.0

	var plate := CylinderMesh.new()
	plate.top_radius = 1.0
	plate.bottom_radius = 1.0
	plate.height = PLATE_THICKNESS
	plate.radial_segments = 6
	plate.rings = 1
	_plate_mat = ShaderMaterial.new()
	_plate_mat.shader = PLATE_SHADER
	_plate_mat.set_shader_parameter("color", shell_color)
	# Pale shells would bloom into a white blob at full energy.
	_plate_mat.set_shader_parameter("energy", 2.1 - 0.9 * shell_color.get_luminance())
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_custom_data = true
	mm.mesh = plate
	mm.instance_count = n
	cage = MultiMeshInstance3D.new()
	cage.multimesh = mm
	cage.material_override = _plate_mat
	add_child(cage)
	_write_plates()

	var gem := SphereMesh.new()   # few segments: a cut stone
	gem.radius = 1.0
	gem.height = 2.0
	gem.radial_segments = 6
	gem.rings = 3
	_core_mat = ShaderMaterial.new()
	_core_mat.shader = CORE_SHADER
	_core_mat.set_shader_parameter("color", core_color)
	core = MeshInstance3D.new()
	core.mesh = gem
	core.material_override = _core_mat
	add_child(core)

	var quad := QuadMesh.new()
	quad.size = Vector2(1, 1)
	_halo_mat = ShaderMaterial.new()
	_halo_mat.shader = HALO_SHADER
	_halo_mat.set_shader_parameter("color", core_color.lerp(shell_color, 0.4))
	halo = MeshInstance3D.new()
	halo.mesh = quad
	halo.material_override = _halo_mat
	add_child(halo)


## Glowing lines from points on the ICE (local to it) to points on the
## data (global). Built once; they stay put while the ICE bobs.
func tether(from_local: Array, to_global: Array) -> void:
	var line := CylinderMesh.new()
	line.top_radius = 1.0
	line.bottom_radius = 1.0
	line.height = 1.0
	line.radial_segments = 6
	line.rings = 1
	line.cap_top = false
	line.cap_bottom = false
	_tether_mat = ShaderMaterial.new()
	_tether_mat.shader = TETHER_SHADER
	_tether_mat.set_shader_parameter("color", shell_color)
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = line
	mm.instance_count = from_local.size()
	for i in from_local.size():
		var a: Vector3 = global_transform * (from_local[i] as Vector3)
		var b: Vector3 = to_global[i]
		var dir := b - a
		var basis := Basis(Quaternion(Vector3.UP, dir.normalized())) \
			* Basis.from_scale(Vector3(0.07, dir.length(), 0.07))
		mm.set_instance_transform(i, Transform3D(basis, (a + b) / 2))
	tethers = MultiMeshInstance3D.new()
	tethers.multimesh = mm
	tethers.material_override = _tether_mat
	tethers.top_level = true
	add_child(tethers)


## Shows enough plates for shell out of max_shell. Lost plates break off
## in a shard burst, nearest the camera first; regained ones grow back.
func set_shell(shell: int, max_shell: int) -> void:
	var n := _normals.size()
	var want := 0
	if shell > 0:
		want = clampi(ceili(n * float(shell) / maxf(max_shell, 1.0)), 1, n)
	var standing: Array[int] = []
	var gone: Array[int] = []
	for i in n:
		(standing if _want[i] > 0.5 else gone).append(i)
	var by_nearest := func(a: int, b: int) -> bool:
		return _plate_world(a).z > _plate_world(b).z
	if standing.size() > want:
		standing.sort_custom(by_nearest)
		for k in standing.size() - want:
			_break_plate(standing[k])
	elif standing.size() < want:
		gone.sort_custom(by_nearest)
		for k in want - standing.size():
			var i := gone[k]
			_want[i] = 1.0
			_push[i] = 0.8
	_plates_dirty = true


func set_core(core_hp: int, max_core: int) -> void:
	_core_frac = clampf(float(core_hp) / maxf(max_core, 1.0), 0.0, 1.0)


func flash_shell() -> void:
	_shell_flash = 1.0
	if _want.count(1.0) == 0:
		_core_flash = maxf(_core_flash, 0.6)


func hit_core() -> void:
	_core_flash = 1.0
	_kick = 0.35


## Where beams land: the front of the cage, or the core once it is bare.
func aim_point() -> Vector3:
	var bare := true
	for w in _want:
		if w > 0.5:
			bare = false
			break
	return global_position + Vector3(0, 0, 1.0 if bare else RADIUS)


## Breaks every remaining plate, then the core collapses.
func die() -> void:
	_dying = true
	var order: Array[int] = []
	for i in _normals.size():
		if _want[i] > 0.5:
			order.append(i)
	for k in order.size():
		get_tree().create_timer(k * 0.03).timeout.connect(_break_plate.bind(order[k]))
	_core_flash = 1.0
	if _tether_mat:
		create_tween().tween_method(func(v): _tether_mat.set_shader_parameter("energy", v),
			1.5, 0.0, 0.8)


func _break_plate(i: int) -> void:
	if _want[i] < 0.5:
		return
	_want[i] = 0.0
	_flash[i] = 1.0
	_plates_dirty = true
	var burst := CPUParticles3D.new()
	burst.top_level = true
	burst.one_shot = true
	burst.emitting = false
	burst.amount = 12
	burst.lifetime = 0.8
	burst.explosiveness = 1.0
	burst.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	burst.emission_sphere_radius = _plate_radius * 0.6
	burst.direction = cage.global_basis * _normals[i]
	burst.spread = 45
	burst.initial_velocity_min = 3.0
	burst.initial_velocity_max = 8.0
	burst.gravity = Vector3(0, -6, 0)
	burst.particle_flag_rotate_y = true
	burst.angle_max = 360
	burst.angular_velocity_min = -400
	burst.angular_velocity_max = 400
	var fade := Curve.new()
	fade.add_point(Vector2(0, 1))
	fade.add_point(Vector2(1, 0))
	burst.scale_amount_curve = fade
	var shard := PrismMesh.new()
	shard.size = Vector3(0.3, 0.4, 0.06)
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.albedo_color = shell_color * 3.0
	shard.material = mat
	burst.mesh = shard
	add_child(burst)
	burst.global_position = _plate_world(i)
	burst.emitting = true
	get_tree().create_timer(1.2).timeout.connect(burst.queue_free)


func _plate_world(i: int) -> Vector3:
	return cage.global_transform * (_normals[i] * (RADIUS + _push[i]))


func _write_plates() -> void:
	var mm := cage.multimesh
	for i in _normals.size():
		var s := _scale[i]
		var r := _plate_radius * s
		var basis := Basis(Quaternion(Vector3.UP, _normals[i])) \
			* Basis(Vector3.UP, _rolls[i]) * Basis.from_scale(Vector3(r, maxf(s, 0.001), r))
		if s <= 0.001:
			basis = Basis.from_scale(Vector3.ZERO)
		mm.set_instance_transform(i, Transform3D(basis, _normals[i] * (RADIUS + _push[i])))
		mm.set_instance_custom_data(i, Color(_flash[i], 0, 0, 0))
	_plates_dirty = false


func _process(delta: float) -> void:
	cage.rotate_y(delta * 0.12)
	for i in _normals.size():
		if _want[i] < 0.5 and _scale[i] > 0.0:
			_scale[i] = maxf(_scale[i] - delta * 3.5, 0.0)
			_push[i] += delta * 5.0
			_plates_dirty = true
		elif _want[i] > 0.5 and (_scale[i] < 1.0 or _push[i] > 0.0):
			_scale[i] = minf(_scale[i] + delta * 2.5, 1.0)
			_push[i] = maxf(_push[i] - delta * 1.6, 0.0)
			_flash[i] = maxf(_flash[i], 0.5 * (1.0 - _scale[i]))
			_plates_dirty = true
		if _flash[i] > 0.0:
			_flash[i] = maxf(_flash[i] - delta * 3.0, 0.0)
			_plates_dirty = true
	if _plates_dirty:
		_write_plates()
	_shell_flash = maxf(_shell_flash - delta * 3.0, 0.0)
	_plate_mat.set_shader_parameter("flash", _shell_flash)

	# The core: a slow heartbeat, quicker and hotter when an attack is due.
	_phase += delta * TAU * (1.2 if threat else 0.5)
	var beat := 0.5 + 0.5 * sin(_phase)
	_core_shown = lerpf(_core_shown, _core_frac, minf(delta * 4.0, 1.0))
	_kick = maxf(_kick - delta * 1.6, 0.0)
	_core_flash = maxf(_core_flash - delta * 2.5, 0.0)
	_heat = move_toward(_heat, 0.6 if threat else 0.0, delta * 1.5)
	var size := lerpf(0.45, 1.0, _core_shown) * (1.0 + 0.07 * beat + _kick)
	if _dying:
		_death += delta
		size *= clampf(1.0 + _death * 1.5 - _death * _death * 3.0, 0.0, 2.0)
	core.scale = Vector3(size * 1.1, size * 1.45, size * 1.1)
	core.rotate_y(delta * 0.25)
	var energy := lerpf(0.6, 1.4, _core_shown) * (1.4 if exposed else 1.0) * (0.85 + 0.3 * beat)
	_core_mat.set_shader_parameter("energy", energy)
	_core_mat.set_shader_parameter("flash", _core_flash)
	_core_mat.set_shader_parameter("heat", _heat)
	var glow := size * 5.0 * (1.0 + _death * 2.0)
	halo.scale = Vector3(glow, glow, glow)
	_halo_mat.set_shader_parameter("energy",
		(0.22 + 0.18 * beat + _core_flash * 0.8) * (1.0 - clampf(_death, 0.0, 1.0)))
	_halo_mat.set_shader_parameter("color", core_color.lerp(Color(1.0, 0.22, 0.18), _heat))
