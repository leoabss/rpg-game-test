@tool
class_name TimeOfDayPreset
extends Resource
## Un horario del día (mañana, mediodía, atardecer, noche) para TimeOfDay: sol,
## ambiente, niebla, cielo, fondo, faroles, efectos y sonido ambiente.
## Todos los valores numéricos y de color se interpolan al cambiar de horario
## (TimeOfDay.lerp_presets), así que no hace falta nada especial para agregar uno.

@export var display_name: String = ""

@export_group("Sol")
@export var sun_color: Color = Color(1.0, 0.82, 0.6)
@export_range(0.0, 8.0, 0.05) var sun_energy: float = 2.2
@export_range(1.0, 89.0, 0.5) var sun_elevation_degrees: float = 28.0
@export_range(-180.0, 180.0, 0.5) var sun_azimuth_degrees: float = -60.0
@export_range(0.0, 10.0, 0.1) var shadow_softness: float = 1.5
## Halo del sol en la niebla volumétrica.
@export_range(0.0, 4.0, 0.05) var sun_fog_energy: float = 0.4

@export_group("Ambiente y niebla")
@export var ambient_color: Color = Color(0.5, 0.62, 0.85)
@export_range(0.0, 4.0, 0.01) var ambient_energy: float = 0.55
@export_range(0.0, 0.1, 0.001) var fog_density: float = 0.005
@export var fog_color: Color = Color(0.85, 0.85, 0.9)
## Luz propia de la niebla (de noche le da un tono azul sin luz).
@export var fog_emission: Color = Color(0.015, 0.018, 0.025)

@export_group("Cielo y fondo")
@export var sky_top_color: Color = Color(0.36, 0.5, 0.72)
@export var sky_horizon_color: Color = Color(0.85, 0.78, 0.68)
@export var cloud_color: Color = Color(1.0, 0.95, 0.9)
@export_range(0.0, 1.0, 0.01) var cloud_coverage: float = 0.45
@export_range(0.0, 1.0, 0.01) var stars: float = 0.0
## Color al que tienden colinas y montañas con la distancia (perspectiva aérea).
@export var haze_color: Color = Color(0.75, 0.75, 0.8)
## Oscurecimiento de las sombras de nubes (0 = sin sombras).
@export_range(0.0, 1.0, 0.01) var cloud_shadow_strength: float = 0.3

@export_group("Imagen")
@export_range(0.1, 4.0, 0.01) var exposure: float = 1.0
@export_range(0.0, 4.0, 0.01) var glow_intensity: float = 0.9
@export_range(0.0, 1.0, 0.01) var glow_bloom: float = 0.08
@export_range(0.0, 4.0, 0.01) var glow_threshold: float = 0.85
@export_range(0.0, 2.0, 0.01) var saturation: float = 1.12
@export_range(0.0, 2.0, 0.01) var contrast: float = 1.06
@export_range(0.0, 1.0, 0.01) var vignette_intensity: float = 0.35
@export var vignette_color: Color = Color(0.06, 0.03, 0.02)

@export_group("Faroles")
## Multiplicador de la energía de las OmniLight de los faroles (0 = apagados).
@export_range(0.0, 5.0, 0.05) var lamp_energy: float = 1.0
## Multiplicador del alcance.
@export_range(0.5, 3.0, 0.05) var lamp_range: float = 1.0
## Brillo del halo dibujado sobre la cabeza del farol (sprite aditivo).
@export_range(0.0, 4.0, 0.05) var lamp_glow: float = 0.0

@export_group("Partículas")
@export var dust_color: Color = Color(1.0, 0.85, 0.6)
## Fracción de motas de polvo / luz activas (0..1).
@export_range(0.0, 1.0, 0.01) var dust_amount: float = 0.6
@export_range(0.0, 1.0, 0.01) var leaves_amount: float = 1.0
@export_range(0.0, 1.0, 0.01) var fireflies_amount: float = 0.0

@export_group("Sonido ambiente")
## Volumen relativo (0..1) de cada capa.
@export_range(0.0, 1.0, 0.01) var wind_volume: float = 0.6
@export_range(0.0, 1.0, 0.01) var birds_volume: float = 0.5
@export_range(0.0, 1.0, 0.01) var crickets_volume: float = 0.0
