shader_type spatial;
// Colinas / montañas de fondo (BackdropHills). Copas de bosque por ruido sobre una
// cuadrícula de píxeles en el mundo (se lee como bosque denso a lo lejos) y
// perspectiva aérea: con la distancia a la cámara y la altura tiende a
// `haze_color` (lo pone TimeOfDay), que se suma como luz propia para no
// oscurecerse en sombra. El DOF de la cámara termina de desenfocarlo.
render_mode cull_disabled, specular_disabled;

uniform vec3 color_low : source_color = vec3(0.17, 0.27, 0.12);
uniform vec3 color_high : source_color = vec3(0.3, 0.4, 0.18);
uniform vec3 haze_color : source_color = vec3(0.86, 0.7, 0.6);
uniform float haze_amount : hint_range(0.0, 1.0) = 0.55;
uniform float haze_near = 60.0;
uniform float haze_far = 220.0;
uniform float canopy_size = 2.2;
uniform float height_max = 30.0;
uniform float pixel_m = 0.35;

varying vec3 world_pos;

float hash(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
}

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	if (!FRONT_FACING) {
		NORMAL = -NORMAL;
	}
	vec3 wp = (floor(world_pos / pixel_m) + 0.5) * pixel_m;
	float hf = clamp(wp.y / max(height_max, 1.0), 0.0, 1.0);
	vec3 col = mix(color_low, color_high, hf * 0.6);
	if (canopy_size > 0.0) {
		// Copas: manchas redondas (ruido de valor en dos escalas) con lado iluminado
		// arriba y oscuro abajo de cada copa.
		vec2 q = vec2(wp.x + wp.z * 0.37, wp.y * 1.6 + wp.z * 0.21) / canopy_size;
		float n = vnoise(q) * 0.65 + vnoise(q * 2.3 + 5.0) * 0.35;
		float n_up = vnoise(q + vec2(0.0, 0.25)) * 0.65 + vnoise((q + vec2(0.0, 0.25)) * 2.3 + 5.0) * 0.35;
		float shade = clamp((n_up - n) * 5.0 + 0.5, 0.0, 1.0);
		col *= mix(0.62, 1.18, floor(n * 4.0) / 4.0) * mix(0.85, 1.1, shade);
	}
	float dist = length(world_pos - CAMERA_POSITION_WORLD);
	float hz = smoothstep(haze_near, haze_far, dist) * haze_amount + hf * 0.18;
	hz = clamp(hz, 0.0, 0.92);
	ALBEDO = col * (1.0 - hz);
	EMISSION = haze_color * hz * 0.7;
	ROUGHNESS = 1.0;
}
