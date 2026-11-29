shader_type sky;
// Cielo HD-2D: degradado cenit/horizonte, sol, nubes suaves estáticas y
// estrellas de noche. Los colores los pone TimeOfDay según el horario.
// Sin TIME a propósito: un cielo que usa TIME se re-renderiza (y su radiancia)
// cada frame; el movimiento lo dan las sombras de nubes sobre el pueblo.

uniform vec3 top_color : source_color = vec3(0.33, 0.42, 0.66);
uniform vec3 horizon_color : source_color = vec3(1.0, 0.72, 0.5);
uniform vec3 ground_color : source_color = vec3(0.3, 0.26, 0.24);
uniform vec3 cloud_color : source_color = vec3(1.0, 0.8, 0.65);
uniform float cloud_coverage : hint_range(0.0, 1.0) = 0.5;
uniform float cloud_scale = 1.6;
uniform float stars : hint_range(0.0, 1.0) = 0.0;
uniform float sun_size = 0.9997;

float hash(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

float noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
}

float fbm(vec2 p) {
	float v = 0.0;
	float a = 0.5;
	for (int i = 0; i < 5; i++) {
		v += a * noise(p);
		p = p * 2.03 + vec2(17.0, 9.0);
		a *= 0.5;
	}
	return v;
}

void sky() {
	vec3 d = EYEDIR;
	float h = d.y;
	vec3 col = mix(horizon_color, top_color, smoothstep(0.0, 0.55, h));
	// Bajo el horizonte: hacia el color del suelo lejano (casi no se ve: lo tapan las colinas).
	col = mix(col, ground_color, smoothstep(0.0, -0.2, h));

	if (h > 0.0) {
		// Estrellas: una por celda en una cuadrícula de dirección, parpadeo fijo por celda.
		if (stars > 0.0) {
			vec2 cell = floor(d.xz / (h + 0.4) * 160.0);
			float s = hash(cell);
			col += vec3(0.9, 0.95, 1.0) * step(0.9965, s) * stars * smoothstep(0.02, 0.25, h) * (0.5 + 0.5 * hash(cell + 3.0));
		}
		// Nubes: proyección sobre un plano alto (se aplastan hacia el horizonte).
		vec2 uv = d.xz / (h + 0.12) * cloud_scale;
		float n = fbm(uv);
		float c = smoothstep(1.0 - cloud_coverage, 1.0 - cloud_coverage + 0.3, n);
		c *= smoothstep(0.0, 0.12, h);
		vec3 cc = mix(cloud_color, cloud_color * 0.75 + horizon_color * 0.15, smoothstep(0.55, 0.85, n));
		col = mix(col, cc, c * 0.85);
	}

	if (LIGHT0_ENABLED) {
		float sd = dot(d, LIGHT0_DIRECTION);
		// Disco y halo del sol (o de la luna), con el color de la luz.
		col += LIGHT0_COLOR * LIGHT0_ENERGY * 0.06 * pow(max(sd, 0.0), 12.0);
		col = mix(col, LIGHT0_COLOR * 1.6, smoothstep(sun_size - 0.0002, sun_size, sd));
	}
	COLOR = col;
}
