extends RefCounted
## Painted sky and one hard evening sun. The sun stands behind the player, up on the left.

const SUN_FROM := Vector3(-0.42, 0.95, 0.45)


static func build(parent: Node3D) -> void:
	var env := Environment.new()
	env.background_mode = Environment.BG_SKY
	var pm := PanoramaSkyMaterial.new()
	pm.panorama = load("res://assets/art/sky.png")
	env.sky = Sky.new()
	env.sky.sky_material = pm
	env.sky.radiance_size = Sky.RADIANCE_SIZE_32
	env.sky.process_mode = Sky.PROCESS_MODE_QUALITY
	env.sky_rotation = Vector3(0, 0.6, 0)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_DISABLED
	env.reflected_light_source = Environment.REFLECTION_SOURCE_DISABLED
	env.tonemap_mode = Environment.TONE_MAPPER_LINEAR
	env.glow_enabled = true
	env.glow_intensity = 0.35
	env.glow_hdr_threshold = 1.0
	env.glow_bloom = 0.04
	var we := WorldEnvironment.new()
	we.name = "Sky"
	we.environment = env
	parent.add_child(we)

	var sun := DirectionalLight3D.new()
	sun.name = "Sun"
	sun.look_at_from_position(SUN_FROM * 10.0, Vector3.ZERO)
	sun.shadow_enabled = true
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
	sun.directional_shadow_split_1 = 0.2
	sun.directional_shadow_max_distance = 60.0
	sun.shadow_blur = 0.8
	sun.shadow_bias = 0.08
	sun.shadow_normal_bias = 2.4
	parent.add_child(sun)
