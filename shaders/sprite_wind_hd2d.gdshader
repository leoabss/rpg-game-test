shader_type spatial;
// Sprites de vegetación (árboles, arbustos, flores, cultivos) con viento.
// Sustituye al material interno del Sprite3D (lo aplica SpriteWind,
// scripts/levels/sprite_wind.gd): billboard Y como el Sprite3D (billboard = 2),
// textura nearest + alpha scissor, ajuste de color y dither de oclusión de
// hd2d_prop_common, y un balanceo suave: la base queda fija y la punta se mueve
// (cuadrático con la altura), con fase distinta por posición en el mundo.
render_mode blend_mix, depth_draw_opaque, cull_disabled, diffuse_burley, specular_schlick_ggx;

#define HD2D_PIXEL_ART
#include "res://shaders/includes/hd2d_prop_common.gdshaderinc"

uniform float alpha_scissor_threshold : hint_range(0.0, 1.0) = 0.5;
group_uniforms viento;
// Altura visible del sprite (m): la punta se desplaza wind_strength * altura.
uniform float sway_height = 1.0;
uniform float wind_strength : hint_range(0.0, 0.3) = 0.04;
uniform float wind_speed : hint_range(0.0, 5.0) = 1.1;
// Componente rápida (hojas), relativa al balanceo principal.
uniform float flutter : hint_range(0.0, 1.0) = 0.3;
group_uniforms;

void vertex() {
	// Billboard Y (mismo código que BaseMaterial3D con BILLBOARD_FIXED_Y).
	MODELVIEW_MATRIX = VIEW_MATRIX * mat4(
			vec4(normalize(cross(vec3(0.0, 1.0, 0.0), INV_VIEW_MATRIX[2].xyz)), 0.0),
			vec4(0.0, 1.0, 0.0, 0.0),
			vec4(normalize(cross(INV_VIEW_MATRIX[0].xyz, vec3(0.0, 1.0, 0.0))), 0.0),
			MODEL_MATRIX[3]);
	MODELVIEW_MATRIX = MODELVIEW_MATRIX * mat4(
			vec4(length(MODEL_MATRIX[0].xyz), 0.0, 0.0, 0.0),
			vec4(0.0, length(MODEL_MATRIX[1].xyz), 0.0, 0.0),
			vec4(0.0, 0.0, length(MODEL_MATRIX[2].xyz), 0.0),
			vec4(0.0, 0.0, 0.0, 1.0));
	MODELVIEW_NORMAL_MATRIX = mat3(MODELVIEW_MATRIX);

	float h = clamp(VERTEX.y / max(sway_height, 0.01), 0.0, 1.0);
	vec2 o = MODEL_MATRIX[3].xz;
	float phase = fract(sin(dot(o, vec2(12.9898, 78.233))) * 43758.5453) * TAU + dot(o, vec2(0.11, 0.07));
	float t = TIME * wind_speed + phase;
	float sway = sin(t) + sin(t * 2.7 + 1.3) * flutter * 0.5;
	VERTEX.x += sway * wind_strength * sway_height * h * h;
}

void fragment() {
	if (!IN_SHADOW_PASS && hd2d_occluded(FRAGCOORD.xy)) {
		discard;
	}
	vec4 t = texture(albedo_texture, UV) * COLOR;
	ALBEDO = hd2d_to_albedo(hd2d_adjust_srgb(t.rgb));
	ALPHA = t.a;
	ALPHA_SCISSOR_THRESHOLD = alpha_scissor_threshold;
	METALLIC = 0.0;
	ROUGHNESS = roughness;
	SPECULAR = specular;
}
