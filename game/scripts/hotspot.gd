# SPDX-License-Identifier: Apache-2.0
## A clickable region of a street scene. Draws HUD-style corner brackets
## while hovered, and its label too while revealed.
class_name Hotspot
extends Control

signal activated(hotspot: Hotspot)
signal hover_changed(hotspot: Hotspot, hovered: bool)

var spec := {}
var hovered := false
var revealed := false
## For a character drawn as its own layer: which of the layer's pixels are
## solid (alpha above half, so not its shadow), and how layer pixels map
## to this control. Clicks elsewhere pass through to what is behind.
var _mask: BitMap
var _px_per_unit := Vector2.ONE
var _origin := Vector2.ZERO


## Fit this hotspot to a character layer's silhouette: the rectangle
## shrinks to the solid pixels, and only they take the pointer.
func use_layer(layer: TextureRect) -> void:
	var img := layer.texture.get_image()
	if img == null:
		return
	if img.is_compressed():
		img.decompress()
	_mask = BitMap.new()
	_mask.create_from_image_alpha(img, 0.5)
	var w := img.get_width()
	var h := img.get_height()
	var lo := Vector2i(w, h)
	var hi := Vector2i(-1, -1)
	for y in range(0, h, 3):          # a coarse scan is plenty for a rectangle
		for x in range(0, w, 3):
			if _mask.get_bit(x, y):
				lo = Vector2i(mini(lo.x, x), mini(lo.y, y))
				hi = Vector2i(maxi(hi.x, x), maxi(hi.y, y))
	if hi.x < 0:
		_mask = null
		return
	var scale := layer.size / Vector2(w, h)
	position = layer.position + Vector2(lo) * scale
	size = Vector2(hi - lo + Vector2i(3, 3)) * scale
	_px_per_unit = Vector2.ONE / scale
	_origin = (position - layer.position) * _px_per_unit


func _has_point(point: Vector2) -> bool:
	if _mask == null:
		return Rect2(Vector2.ZERO, size).has_point(point)
	var px := Vector2i(_origin + point * _px_per_unit)
	var s := _mask.get_size()
	return px.x >= 0 and px.y >= 0 and px.x < s.x and px.y < s.y and _mask.get_bitv(px)


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_STOP
	mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	# A touchscreen has no hover; a long press reveals instead.
	if not Game.mobile:
		mouse_entered.connect(_set_hover.bind(true))
		mouse_exited.connect(_set_hover.bind(false))


func label() -> String:
	var text: String = spec.get("label", "")
	var alts: Dictionary = spec.get("label_if", {})
	for flag in alts:
		if Game.has_flag(flag):
			text = alts[flag]
	return text


func _set_hover(on: bool) -> void:
	hovered = on
	if on:
		Audio.play_sfx("hover")
	hover_changed.emit(self, on)
	queue_redraw()


func _gui_input(event: InputEvent) -> void:
	if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT:
		accept_event()
		if Game.tapped(event) and _has_point(event.position):
			activated.emit(self)


## Show the brackets and the label, as a phone's long press does for
## every hotspot at once.
func reveal(on: bool) -> void:
	revealed = on
	queue_redraw()


func _draw() -> void:
	if revealed:
		var text := label()
		var font: Font = Game.FONT_HEAD
		var px := Game.fs(22)
		var w := font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, px).x
		var at := Vector2((size.x - w) / 2, size.y / 2 + px / 3.0)
		draw_string_outline(font, at, text, HORIZONTAL_ALIGNMENT_LEFT, -1, px, 8, Color.BLACK)
		draw_string(font, at, text, HORIZONTAL_ALIGNMENT_LEFT, -1, px, Game.COLOR_CYAN)
	if not hovered and not revealed:
		return
	var c := Color(Game.COLOR_CYAN, 0.9)
	var r := Rect2(Vector2.ZERO, size).grow(-4)
	var l := minf(28.0, minf(r.size.x, r.size.y) * 0.3)
	for corner in [r.position, Vector2(r.end.x, r.position.y),
			Vector2(r.position.x, r.end.y), r.end]:
		var sx := 1.0 if corner.x == r.position.x else -1.0
		var sy := 1.0 if corner.y == r.position.y else -1.0
		draw_line(corner, corner + Vector2(l * sx, 0), c, 2.0)
		draw_line(corner, corner + Vector2(0, l * sy), c, 2.0)
