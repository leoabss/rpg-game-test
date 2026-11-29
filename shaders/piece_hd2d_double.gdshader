shader_type spatial;
// Piezas modulares pixel art con ajuste de color (cull_disabled). Ver includes/hd2d_piece.gdshaderinc.
render_mode blend_mix, depth_draw_opaque, cull_disabled, diffuse_burley, specular_schlick_ggx;

#define HD2D_PIXEL_ART
#include "res://shaders/includes/hd2d_prop_common.gdshaderinc"
#include "res://shaders/includes/hd2d_piece.gdshaderinc"
