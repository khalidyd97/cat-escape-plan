extends RefCounted
## Best score and settings, kept in the user's Godot data folder.

var path := "user://save.cfg"
var best := 0
var runs := 0
var sound := true
var chaser := "shino"             # who runs after Biscuit: shino or vet


func read() -> void:
	var f := ConfigFile.new()
	if f.load(path) != OK:
		return
	best = maxi(0, int(f.get_value("game", "best", 0)))
	runs = maxi(0, int(f.get_value("game", "runs", 0)))
	sound = bool(f.get_value("game", "sound", true))
	chaser = "vet" if str(f.get_value("game", "chaser", "shino")) == "vet" else "shino"


func write() -> void:
	var f := ConfigFile.new()
	f.set_value("game", "best", best)
	f.set_value("game", "runs", runs)
	f.set_value("game", "sound", sound)
	f.set_value("game", "chaser", chaser)
	f.save(path)
