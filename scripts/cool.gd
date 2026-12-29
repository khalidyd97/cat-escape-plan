extends RefCounted
## Keeps the phone cool: how many pictures per second, and how many dots each one has.

const PLAY_FPS := 60         # never more, also on 120 Hz screens
const REST_FPS := 30         # start screen, pause and results
const DOTS := 800.0          # width of the 3D picture on a phone; menus and text stay fully sharp

var on := true               # tests that measure speed switch this off
var phone := OS.has_feature("mobile") or "--phone" in OS.get_cmdline_user_args()   # --phone: try it on a computer


func rest(quiet: bool) -> void:
	if on:
		var fps := REST_FPS if quiet else PLAY_FPS
		if Engine.max_fps != fps:
			Engine.max_fps = fps


## A paused game has nothing new to show, so it draws only when something changes.
func still(paused: bool) -> void:
	OS.low_processor_usage_mode = paused and on


func fit(view: Viewport) -> void:
	var size: Vector2 = view.size
	view.scaling_3d_scale = clampf(DOTS / maxf(1.0, minf(size.x, size.y)), 0.5, 1.0) if phone else 1.0


## The same picture with less work: one shadow map, simpler shapes far away, no soft glow.
func calm(game: Node3D) -> void:
	var sun: DirectionalLight3D = game.get_node("Sun")
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_ORTHOGONAL
	sun.directional_shadow_max_distance = 45.0
	(game.get_node("Sky") as WorldEnvironment).environment.glow_enabled = false
	game.get_viewport().mesh_lod_threshold = 3.0
