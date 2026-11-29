shader_type spatial;
// Agua animada del arroyo, en estilo pixel art: todo se calcula sobre una
// cuadrícula de `pixel_m` metros en coordenadas del mundo (sin degradados finos).
//  - Textura del pack (agua.png) en dos capas que fluyen a lo largo de +Z.
//  - Ondas suaves (normal perturbada, escalonada) y destellos donde da la luz:
//    el sol de día y los faroles de noche (función light(): sale de cada luz).
//  - Algo de transparencia (se ve el lecho) y espuma en las orillas y alrededor
//    de los puentes. El reflejo del cielo viene de la radiancia del Environment.
render_mode blend_mix, depth_draw_opaque, cull_back, shadows_disabled;

uniform sampler2D albedo_texture : source_color, filter_nearest, repeat_enable;
// Tamaño en metros de una repetición de la textura (px × 0.03 m).
uniform vec2 texture_size_m = vec2(2.94, 1.38);
uniform vec3 tint : source_color = vec3(0.75, 0.95, 1.0);
uniform vec3 deep_color : source_color = vec3(0.08, 0.22, 0.32);
uniform vec3 foam_color : source_color = vec3(0.92, 0.96, 1.0);
// Tamaño del "píxel" del agua en metros (la textura del pack es de 0.03 m/px).
uniform float pixel_m = 0.06;
// Velocidad de la corriente (m/s, hacia +Z) y de las ondas.
uniform float flow_speed = 0.32;
uniform float wave_speed = 1.6;
uniform float wave_strength = 0.35;
// Orillas del cauce (x0, x1) y puentes (z de hasta 4 puentes; 1e6 = ninguno).
uniform vec2 bank_x = vec2(30.0, 34.0);
uniform vec4 bridge_z = vec4(1e6);
uniform float bridge_half_width = 1.3;
uniform float foam_width = 0.22;
uniform float opacity : hint_range(0.0, 1.0) = 0.8;
uniform float roughness_value : hint_range(0.0, 1.0) = 0.12;
uniform float glint_strength = 2.5;

varying vec3 world_pos;
varying float glint_mask;

float hash(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
}

// Altura de las ondas (solo para la normal).
float waves(vec2 p, float t) {
	return sin(p.y * 2.6 - t * wave_speed * 2.0 + sin(p.x * 1.7 + t * 0.7) * 1.4) * 0.5
		+ sin(p.x * 3.9 + p.y * 1.2 + t * wave_speed * 1.3) * 0.3
		+ (vnoise(p * 1.8 + vec2(0.0, -t * flow_speed * 2.0)) - 0.5) * 0.6;
}

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	float t = TIME;
	// Cuadrícula de píxeles en el mundo.
	vec2 p = (floor(world_pos.xz / pixel_m) + 0.5) * pixel_m;

	// Dos capas de la textura fluyendo a distinta velocidad.
	vec2 uv1 = (p + vec2(0.0, -t * flow_speed)) / texture_size_m;
	vec2 uv2 = (p * vec2(0.83, 1.17) + vec2(1.3, -t * flow_speed * 0.62)) / texture_size_m;
	vec3 tex = mix(texture(albedo_texture, uv1).rgb, texture(albedo_texture, uv2).rgb, 0.5);

	// Más profundo (oscuro) en el centro del cauce.
	float edge = min(world_pos.x - bank_x.x, bank_x.y - world_pos.x);
	float center = smoothstep(0.2, (bank_x.y - bank_x.x) * 0.5, edge);
	vec3 col = mix(tex * tint, deep_color + tex * 0.35, center * 0.45);

	// Ondas -> normal escalonada.
	float e = pixel_m;
	float h0 = waves(p, t);
	float hx = waves(p + vec2(e, 0.0), t);
	float hz = waves(p + vec2(0.0, e), t);
	vec2 slope = vec2(h0 - hx, h0 - hz) / e * wave_strength * 0.1;
	slope = floor(slope * 6.0 + 0.5) / 6.0;
	vec3 n_world = normalize(vec3(slope.x, 1.0, slope.y));
	NORMAL = normalize((VIEW_MATRIX * vec4(n_world, 0.0)).xyz);

	// Destellos: píxeles sueltos que cambian de lugar; brillan solo si les llega luz.
	float cell_t = floor(t * 2.5 + hash(floor(p / pixel_m)) * 7.0);
	glint_mask = step(0.955, hash(floor(p / pixel_m) + cell_t * 0.137)) * step(0.15, h0);

	// Espuma: orillas (borde con ruido animado) y alrededor de los puentes.
	float fn = vnoise(p * 3.0 + vec2(0.0, -t * flow_speed * 3.0));
	float foam = step(edge, foam_width * (0.6 + fn));
	for (int i = 0; i < 4; i++) {
		float dz = abs(world_pos.z - bridge_z[i]);
		// Franja aguas abajo y arriba del tablero (donde el agua choca con los apoyos).
		float ring = abs(dz - bridge_half_width);
		foam = max(foam, step(ring, 0.28 * fn) * step(0.4, fn));
		// Bajo el tablero, más oscuro.
		col *= mix(0.75, 1.0, step(bridge_half_width - 0.1, dz));
	}
	col = mix(col, foam_color, foam * 0.85);

	// Posterizado suave: pocos niveles de color, como el resto del pixel art.
	col = floor(col * 24.0 + 0.5) / 24.0;
	ALBEDO = col;
	ROUGHNESS = mix(roughness_value, 0.9, foam);
	SPECULAR = 0.5;
	ALPHA = mix(opacity, 1.0, foam);
}

void light() {
	float ndl = clamp(dot(NORMAL, LIGHT), 0.0, 1.0);
	DIFFUSE_LIGHT += ndl * ATTENUATION * LIGHT_COLOR / PI;
	// Brillo especular escalonado (Blinn-Phong) + destellos de los píxeles marcados.
	vec3 hv = normalize(LIGHT + VIEW);
	float spec = pow(clamp(dot(NORMAL, hv), 0.0, 1.0), 48.0);
	spec = floor(spec * 4.0 + 0.5) / 4.0;
	float glint = glint_mask * (0.25 + 0.75 * ndl);
	SPECULAR_LIGHT += (spec * 0.6 + glint * glint_strength) * ATTENUATION * LIGHT_COLOR / PI;
}
