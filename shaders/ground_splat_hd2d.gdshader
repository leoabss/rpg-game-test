shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

// Suelo de un nivel por zonas (splat map) que mezcla variantes de cada tipo.
//  - splat_map (generado por tools/build_pueblo_principal.py): R = adoquín,
//    G = tierra, B = césped; A < 0.5 = hueco (cauce del arroyo: se descarta).
//  - Los bordes entre zonas se perturban con ruido (no quedan rectos) y se
//    endurecen con `edge_sharpness` (transición corta, estilo pixel art).
//  - Dentro de cada tipo se mezclan 3 variantes con manchas de ruido grandes
//    (`variant_scale`) y con UV desplazadas: así no se nota la repetición.
// UV en coordenadas del MUNDO (x, z): la misma textura empalma entre mallas.

uniform sampler2D splat_map : hint_default_white, filter_linear, repeat_disable;
// x0, z0, ancho, alto (m) del área que cubre el splat map.
uniform vec4 splat_rect = vec4(-64.0, -64.0, 136.0, 104.0);

group_uniforms adoquin;
uniform sampler2D stone_a : source_color, filter_nearest_mipmap_anisotropic, repeat_enable;
uniform sampler2D stone_b : source_color, filter_nearest_mipmap_anisotropic, repeat_enable;
uniform sampler2D stone_c : source_color, filter_nearest_mipmap_anisotropic, repeat_enable;
uniform vec2 stone_a_size = vec2(3.0);  // metros por repetición
uniform vec2 stone_b_size = vec2(3.0);
uniform vec2 stone_c_size = vec2(3.0);
group_uniforms tierra;
uniform sampler2D dirt_a : source_color, filter_nearest_mipmap_anisotropic, repeat_enable;
uniform sampler2D dirt_b : source_color, filter_nearest_mipmap_anisotropic, repeat_enable;
uniform sampler2D dirt_c : source_color, filter_nearest_mipmap_anisotropic, repeat_enable;
uniform vec2 dirt_a_size = vec2(3.0);
uniform vec2 dirt_b_size = vec2(3.0);
uniform vec2 dirt_c_size = vec2(3.0);
group_uniforms cesped;
uniform sampler2D grass_a : source_color, filter_nearest_mipmap_anisotropic, repeat_enable;
uniform sampler2D grass_b : source_color, filter_nearest_mipmap_anisotropic, repeat_enable;
uniform sampler2D grass_c : source_color, filter_nearest_mipmap_anisotropic, repeat_enable;
uniform vec2 grass_a_size = vec2(3.0);
uniform vec2 grass_b_size = vec2(3.0);
uniform vec2 grass_c_size = vec2(3.0);
group_uniforms;

group_uniforms mezcla;
// Tamaño (m) de las manchas de cada variante.
uniform float variant_scale = 8.0;
// Ancho de la transición entre variantes (0 = corte duro).
uniform float variant_softness = 0.06;
// Proporción de la 2.ª y 3.ª variante por tipo (x adoquín, y tierra, z césped):
// umbral del ruido, más alto = menos cobertura.
uniform vec3 variant_b_threshold = vec3(0.5);
uniform vec3 variant_c_threshold = vec3(0.64);
// Perturbación de los bordes entre zonas.
uniform float edge_noise = 0.45;
uniform float edge_scale = 1.4;
uniform float edge_sharpness = 14.0;
group_uniforms;

group_uniforms superficie;
uniform float roughness_value : hint_range(0.0, 1.0) = 0.95;
uniform float specular_value : hint_range(0.0, 1.0) = 0.3;
// Ajuste de color por tipo (multiplicador), para igualar tonos entre texturas.
uniform vec3 stone_tint : source_color = vec3(1.0);
uniform vec3 dirt_tint : source_color = vec3(1.0);
uniform vec3 grass_tint : source_color = vec3(1.0);
group_uniforms;

varying vec3 world_pos;

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

float hash(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), u.x),
			mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), u.x), u.y);
}

float fbm(vec2 p) {
	return vnoise(p) * 0.65 + vnoise(p * 2.03 + 17.0) * 0.35;
}

vec3 variants(sampler2D a, vec2 sa, sampler2D b, vec2 sb, sampler2D c, vec2 sc, vec2 xz, float seed, float tb, float tc) {
	float n1 = fbm(xz / variant_scale + seed);
	float n2 = fbm(xz / (variant_scale * 1.37) + seed + 31.7);
	vec3 col = texture(a, xz / sa).rgb;
	float wb = smoothstep(tb - variant_softness, tb + variant_softness, n1);
	float wc = smoothstep(tc - variant_softness, tc + variant_softness, n2);
	// Desplazamientos de UV distintos por variante: las costuras no coinciden.
	col = mix(col, texture(b, xz / sb + vec2(0.37, 0.61)).rgb, wb);
	col = mix(col, texture(c, xz / sc + vec2(0.71, 0.13)).rgb, wc);
	return col;
}

void fragment() {
	vec2 xz = world_pos.xz;
	vec4 s = texture(splat_map, (xz - splat_rect.xy) / splat_rect.zw);
	if (s.a < 0.5) {
		discard;
	}
	vec3 n = vec3(fbm(xz / edge_scale), fbm(xz / edge_scale + 50.0), fbm(xz / edge_scale + 91.0)) - 0.5;
	vec3 w = s.rgb + n * edge_noise;
	w = exp((w - max(max(w.x, w.y), w.z)) * edge_sharpness);
	w /= (w.x + w.y + w.z);

	// Sin ramas: muestrear dentro de un if divergente rompe las derivadas de mipmap.
	vec3 col = w.r * stone_tint * variants(stone_a, stone_a_size, stone_b, stone_b_size, stone_c, stone_c_size, xz, 3.1, variant_b_threshold.x, variant_c_threshold.x);
	col += w.g * dirt_tint * variants(dirt_a, dirt_a_size, dirt_b, dirt_b_size, dirt_c, dirt_c_size, xz, 7.9, variant_b_threshold.y, variant_c_threshold.y);
	col += w.b * grass_tint * variants(grass_a, grass_a_size, grass_b, grass_b_size, grass_c, grass_c_size, xz, 12.3, variant_b_threshold.z, variant_c_threshold.z);
	ALBEDO = col;
	ROUGHNESS = roughness_value;
	SPECULAR = specular_value;
}
