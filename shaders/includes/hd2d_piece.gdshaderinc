// Fragment común de piece_hd2d / piece_hd2d_double (piezas modulares pixel art):
// textura nearest con alpha scissor + ajuste de color y dither de oclusión de
// hd2d_prop_common. Lo aplica PieceTone (scripts/levels/piece_tone.gd) en lugar
// del StandardMaterial3D importado del .glb, para corregir el tono de la piedra
// (bajo el sol cálido se veía naranja) sin tocar los edificios.

uniform float alpha_scissor_threshold : hint_range(0.0, 1.0) = 0.5;

void fragment() {
	if (!IN_SHADOW_PASS && hd2d_occluded(FRAGCOORD.xy)) {
		discard;
	}
	vec4 t = texture(albedo_texture, UV);
	ALBEDO = hd2d_to_albedo(hd2d_adjust_srgb(t.rgb));
	ALPHA = t.a;
	ALPHA_SCISSOR_THRESHOLD = alpha_scissor_threshold;
	METALLIC = 0.0;
	ROUGHNESS = roughness;
	SPECULAR = specular;
}
