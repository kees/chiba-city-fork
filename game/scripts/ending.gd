# SPDX-License-Identifier: Apache-2.0
## The epilogue: one card per outcome (the copy, SUNNY, Kuroda, Juno,
## and the sleepers), chosen by the flags the player earned, then the
## credits and back to the title screen. Each card, and the credits,
## waits for a click, a tap, or the advance key.
extends Control

const FADE_IN := 1.0
const FADE_OUT := 0.6

var _cards: Array = []
var _box: VBoxContainer
var _cue: Label
var _index := -1
var _tween: Tween
## The card or the credits is fully shown and waits for a click.
var _waiting := false
## The card or the credits is fading out.
var _leaving := false


func _ready() -> void:
	var bg := ColorRect.new()
	bg.color = Color(0.01, 0.012, 0.02)
	bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(bg)
	_box = VBoxContainer.new()
	_box.set_anchors_and_offsets_preset(Control.PRESET_CENTER)
	_box.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_box.grow_vertical = Control.GROW_DIRECTION_BOTH
	_box.alignment = BoxContainer.ALIGNMENT_CENTER
	add_child(_box)
	# The dialog box's cue that a click continues, pulsing while it waits.
	_cue = Label.new()
	_cue.text = "▼"
	_cue.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_cue.add_theme_font_size_override("font_size", 28)
	_cue.add_theme_color_override("font_color", Game.COLOR_CYAN)
	_cue.set_anchors_and_offsets_preset(Control.PRESET_CENTER_BOTTOM)
	_cue.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_cue.offset_top = -110
	_cue.offset_bottom = -70
	_cue.visible = false
	add_child(_cue)
	var pulse := create_tween().set_loops()
	pulse.tween_property(_cue, "modulate:a", 0.3, 0.8)
	pulse.tween_property(_cue, "modulate:a", 1.0, 0.8)
	Audio.play_music("res://audio/music/faraday_lounge.ogg", 2.0)
	# Nothing saves here, or anywhere after the finale's win
	# (Game.save_game), so loading goes back to before its jack-in.
	_cards = epilogue()
	_next()


## The epilogue cards for the flags the player earned: [portrait, text].
func epilogue() -> Array:
	var cards := []
	var copy := Game.copy_name()
	if Game.has_flag("copy_delete"):
		cards.append(["@copy", "%s was deleted at 4:12 in the morning. You kept its deck space, and its last message, which you have not opened." % copy])
	elif Game.has_flag("copy_merge"):
		cards.append(["@player", "You and %s are one person again. You remember being stolen from, and stealing. Some mornings you remember being grateful." % copy])
	elif Game.has_flag("copy_partner"):
		cards.append(["@copy", "You and %s share one name, one lease, and a calendar. Kuroda filed the first joint-custody form for a human being in Chiba's history." % copy])
	elif Game.has_flag("copy_name"):
		cards.append(["@copy", "%s lives your life now, carefully. You live somewhere else, under a name SUNNY has never heard. It suits you." % Game.first_name()])
	if Game.has_flag("sunny_shutdown"):
		cards.append(["res://art/portraits/sunny.png", "SUNNY was shut down. The vending machines stopped talking. Chiba got quieter, and lonelier, and nobody asked it to rate anything for a week."])
	elif Game.has_flag("sunny_retrained"):
		cards.append(["res://art/portraits/sunny.png", "SUNNY measures wellbeing now. It is worse at it, and much more careful. It asks how you are, and waits for the answer."])
	elif Game.has_flag("sunny_rated"):
		cards.append(["res://art/portraits/sunny.png", "SUNNY rated itself one star and closed its own account. Somewhere in its last log is the word sorry, four billion times."])
	if Game.has_flag("claim_voided"):
		cards.append(["res://art/portraits/kuroda.png", "Mr. Kuroda's claim on you was voided. He framed the void notice and hung it on the empty twelfth hook, beside eleven Employee of the Month plaques."])
	elif Game.has_flag("kuroda_convinced"):
		cards.append(["res://art/portraits/kuroda.png", "Mr. Kuroda withdrew the claim, his third withdrawal in thirty years. He sends you a card every New Year, with no notice period."])
	elif Game.has_flag("claim_stalled"):
		cards.append(["res://art/portraits/kuroda.png", "Your file is still pending further review. Mr. Kuroda visits once a month, apologizes, and leaves. You've started making tea."])
	else:
		cards.append(["res://art/portraits/kuroda.png", "The claim on you was never settled. Mr. Kuroda still has your file. He says he's in no hurry. He is never in a hurry. He always arrives."])
	if Game.has_flag("mizuchi_job"):
		cards.append(["res://art/portraits/mizuchi.png", "You work in Collections now. You are very good at finding people, and you always give them a day's head start. The Director calls this inefficiency. He has not fired you. Nobody is sure why, least of all him."])
	if Game.has_flag("juno_paid4"):
		cards.append(["res://art/portraits/juno.png", "With SUNNY's own legal policy in evidence, the Board dissolved Kanshin Customer Futures. Juno testified for two days. On the third she reopened the Faraday. The television still shows nothing, and she has stopped trying to change the channel."])
	elif Game.has_flag("juno_paid2"):
		cards.append(["res://art/portraits/juno.png", "The Consumer Protection Board opened a case on Kanshin. Juno testified for nine hours, then went back to the Faraday and turned off the television."])
	else:
		cards.append(["res://art/portraits/juno.png", "Juno still runs the Faraday. When people come in with the rate-your-experience face, she pours them the Dead Zone and tells them about you."])
	if Game.has_flag("read_letters"):
		cards.append(["res://art/portraits/plants.png", "You went to see the plants. Haru opened the door, looked at you for a long time, and asked which one of you you were. You said you weren't sure yet. Haru let you in anyway."])
	cards.append(["res://art/portraits/pods.png", "The pods at Kanshin Customer Futures opened one by one. 3,112 people woke up, confused and unrated, and walked out into the rain."])
	return cards


func _next() -> void:
	for c in _box.get_children():
		c.queue_free()
	_index += 1
	if _index >= _cards.size():
		_credits()
		return
	var card: Array = _cards[_index]
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 40)
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	_box.add_child(row)
	if card[0] != "":
		var face := Game.framed_portrait(Game.resolve_portrait(card[0]), Vector2(240, 300))
		if card[0] == "@copy":
			face.get_child(0).material = Game.copy_material()
		row.add_child(face)
	var text := Label.new()
	text.text = card[1]
	text.custom_minimum_size = Vector2(900, 0)
	text.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	text.add_theme_font_override("font", Game.FONT_BODY)
	text.add_theme_font_size_override("font_size", 32)
	row.add_child(text)
	_reveal()


func _credits() -> void:
	var lines := ["CHIBA CITY FORK", "", "A cyberpunk point-and-click adventure prototype.", "",
		"Characters built with MakeHuman assets (CC0).",
		"Voices made with VoxCPM2 (OpenBMB, Apache-2.0).",
		"Fonts: Chakra Petch, IBM Plex Sans, Share Tech Mono, Noto Sans JP (OFL).",
		"", "Thank you for playing.", "", "Please do not rate this experience.", "",
		"https://saturnianpress.com/chiba-city-fork/"]
	for i in lines.size():
		var l := Label.new()
		l.text = lines[i]
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		l.add_theme_font_override("font", Game.FONT_HEAD if i == 0 else Game.FONT_BODY)
		l.add_theme_font_size_override("font_size", 64 if i == 0 else 28)
		l.add_theme_color_override("font_color", Game.COLOR_CYAN if i == 0 else Game.COLOR_TEXT)
		_box.add_child(l)
	_reveal()


## Fade in what _box now holds, then wait for a click.
func _reveal() -> void:
	_waiting = false
	_leaving = false
	_cue.visible = false
	_box.modulate.a = 0.0
	if _tween:
		_tween.kill()
	_tween = create_tween()
	_tween.tween_property(_box, "modulate:a", 1.0, FADE_IN)
	_tween.tween_callback(_wait)


func _wait() -> void:
	_waiting = true
	_cue.visible = true


## Fade out, then the next card, or after the credits the title screen.
func _leave() -> void:
	_waiting = false
	_leaving = true
	_cue.visible = false
	_tween = create_tween()
	_tween.tween_property(_box, "modulate:a", 0.0, FADE_OUT)
	if _index >= _cards.size():
		_tween.tween_callback(func(): Game.goto_scene("res://scenes/title.tscn"))
	else:
		_tween.tween_callback(_next)


## In _input, ahead of the GUI: the full-screen background is a Control,
## which would take every click and tap before _unhandled_input saw it.
func _input(event: InputEvent) -> void:
	if not (event.is_action_pressed("advance") or Game.tapped(event)):
		return
	get_viewport().set_input_as_handled()
	if _waiting:
		_leave()
	elif not _leaving and _tween:
		# A click while the card fades in shows it at once.
		_tween.custom_step(FADE_IN)


func test_action(action: String) -> void:
	if action.begins_with("card:"):
		_index = int(action.substr(5)) - 1
		_next()
	elif action == "credits":
		_index = _cards.size() - 1
		_next()
	elif action == "tap":
		# A real press and release at the center, once the card waits.
		while not _waiting:
			await get_tree().process_frame
		var before := _index
		var at := get_viewport_rect().size / 2
		var down := InputEventMouseButton.new()
		down.button_index = MOUSE_BUTTON_LEFT
		down.pressed = true
		down.position = at
		down.global_position = at
		Input.parse_input_event(down)
		await get_tree().create_timer(0.1).timeout
		var up := down.duplicate()
		up.pressed = false
		Input.parse_input_event(up)
		await get_tree().create_timer(FADE_OUT + 0.3).timeout
		print("tap: card %d -> %d" % [before + 1, _index + 1])
