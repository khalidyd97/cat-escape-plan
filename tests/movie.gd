extends "res://tests/bot.gd"
## Films the break-out, a run by the automatic player and the end.
## Usage: godot --path . --fixed-fps 30 --write-movie out.avi --resolution 540x960 --script tests/movie.gd

func _init() -> void:
	await open_game("movie", 8)
	await wait(0.4)
	game.start_run(true)
	await wait(8.5)
	bot = false
	while not game.sim.caught:
		await tick()
	await wait(1.7)
	close_game()
	quit()
