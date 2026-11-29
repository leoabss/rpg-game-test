shader_type spatial;
// Halo aditivo sobre la cabeza de un farol (lo crea TimeOfDay en cada OmniLight
// de los faroles). Billboard completo, sin luz; anillos escalonados para que
// combine con el pixel art. `energy` lo pone el horario (0 de día, alto de noche).
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled;

uniform vec3 color : source_color = vec3(1.0, 0.68, 0.32);
uniform float energy = 1.0;
// Pasos del degradado (pixel art: sin degradado continuo).
uniform float steps = 6.0;

void vertex() {
	MODELVIEW_MATRIX = VIEW_MATRIX * mat4(INV_VIEW_MATRIX[0], INV_VIEW_MATRIX[1], INV_VIEW_MATRIX[2], MODEL_MATRIX[3]);
}

void fragment() {
	// Cuadrícula de 24 px en el quad para que el halo se vea pixelado.
	vec2 uv = (floor(UV * 24.0) + 0.5) / 24.0;
	float d = length(uv - 0.5) * 2.0;
	float glow = pow(clamp(1.0 - d, 0.0, 1.0), 2.2);
	glow = floor(glow * steps + 0.5) / steps;
	float core = step(d, 0.18);
	ALBEDO = color * (glow * 0.9 + core * 1.6) * energy;
}
