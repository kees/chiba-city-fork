# SPDX-License-Identifier: Apache-2.0
## Music with crossfades, one-shot sound effects, and voice lines.
extends Node

const MUSIC_DB := -8.0
const SFX_DB := -4.0

var _music: Array[AudioStreamPlayer] = []
var _active := 0
var _current_path := ""
var _voice: AudioStreamPlayer
var _sfx: Array[AudioStreamPlayer] = []


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	# Buses come from the Settings autoload, which loads first.
	for i in 2:
		var p := AudioStreamPlayer.new()
		p.volume_db = -80.0
		p.bus = "Music"
		add_child(p)
		_music.append(p)
	_voice = AudioStreamPlayer.new()
	_voice.bus = "Voice"
	add_child(_voice)
	for i in 6:
		var p := AudioStreamPlayer.new()
		p.volume_db = SFX_DB
		p.bus = "SFX"
		add_child(p)
		_sfx.append(p)


func play_music(path: String, fade := 1.5) -> void:
	if path == _current_path:
		return
	_current_path = path
	var old := _music[_active]
	_active = 1 - _active
	var new := _music[_active]
	if ResourceLoader.exists(path):
		var stream: AudioStream = load(path)
		if stream is AudioStreamOggVorbis:
			stream.loop = true
		new.stream = stream
		new.volume_db = -40.0
		new.play()
		create_tween().tween_property(new, "volume_db", MUSIC_DB, fade)
	var tw := create_tween()
	tw.tween_property(old, "volume_db", -80.0, fade)
	tw.tween_callback(old.stop)


func play_sfx(sfx_name: String, pitch := 1.0) -> void:
	var path := "res://audio/sfx/%s.ogg" % sfx_name
	if not ResourceLoader.exists(path):
		return
	for p in _sfx:
		if not p.playing:
			p.stream = load(path)
			p.pitch_scale = pitch
			p.play()
			return


## Play the voice file for a dialog line ID, picking the pronoun variant
## if one exists. Returns false if the line has no recording.
func play_voice(line_id: String) -> bool:
	stop_voice()
	for path in ["res://audio/voice/%s.%s.ogg" % [line_id, Game.pronouns],
			"res://audio/voice/%s.ogg" % line_id]:
		if ResourceLoader.exists(path):
			_voice.stream = load(path)
			_voice.play()
			return true
	return false


func stop_voice() -> void:
	_voice.stop()


func voice_playing() -> bool:
	return _voice.playing
