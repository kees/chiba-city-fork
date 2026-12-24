# SPDX-License-Identifier: Apache-2.0
## The items, knowledge, deck, or goals browser on its own, opened from the street
## with Tab (Game.cycle_browser) or the HUD buttons. Pauses the scene while
## open.
class_name Browser
extends CanvasLayer

var _kind: String
var _panel: Control
var _closing := false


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
	match _kind:
		"items":
			_panel = ItemsPanel.new()
			_panel.closed.connect(close)
		"deck":
			var deck := DeckPanel.new()
			deck.browse_hint = "TAB  goals"
			deck.closed.connect(func(_confirmed): close())
			_panel = deck
		"goals":
			_panel = GoalsPanel.new()
			_panel.closed.connect(close)
		_:
			_panel = NotebookPanel.new()
			_panel.closed.connect(close)
	add_child(_panel)
	Audio.play_sfx("click")


func close() -> void:
	if _closing or is_queued_for_deletion():
		return
	_closing = true
	# Tab moves on without the deck's DONE: keep what was chosen anyway.
	if _panel is DeckPanel and is_instance_valid(_panel):
		_panel.save_loadout()
	get_tree().paused = false
	name = "BrowserClosing"   # free the name for the next browser at once
	queue_free()
