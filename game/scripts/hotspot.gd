# SPDX-License-Identifier: Apache-2.0
## A clickable region of a street scene. Draws HUD-style corner brackets
## while hovered.
class_name Hotspot
extends Control

signal activated(hotspot: Hotspot)
signal hover_changed(hotspot: Hotspot, hovered: bool)

var spec := {}
var hovered := false


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_STOP
	mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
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
	if event is InputEventMouseButton and event.pressed \
			and event.button_index == MOUSE_BUTTON_LEFT:
		accept_event()
		activated.emit(self)


func _draw() -> void:
	if not hovered:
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
