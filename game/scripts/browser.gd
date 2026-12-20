# SPDX-License-Identifier: Apache-2.0
## The items or knowledge browser on its own, opened from the street with
## Tab (Game.cycle_browser) or the HUD buttons. Pauses the scene while open.
class_name Browser
extends CanvasLayer

var _kind: String


func _init(kind: String) -> void:
	_kind = kind
	set_meta("kind", kind)


func _ready() -> void:
	layer = 45
	process_mode = Node.PROCESS_MODE_ALWAYS
	get_tree().paused = true
	var dim := ColorRect.new()
	dim.color = Color(0, 0, 0, 0.6)
	dim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(dim)
	var panel: Control = ItemsPanel.new() if _kind == "items" else NotebookPanel.new()
	add_child(panel)
	panel.closed.connect(close)
	Audio.play_sfx("click")


func close() -> void:
	if is_queued_for_deletion():
		return
	get_tree().paused = false
	name = "BrowserClosing"   # free the name for the next browser at once
	queue_free()
