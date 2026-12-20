# -*- coding: utf-8 -*-
"""
config.py — Paramètres modifiables de la scène « L'Observateur ».

Toutes les valeurs de dimensionnement, de position, de timeline et de rendu
sont centralisées ici afin de pouvoir ajuster la scène sans toucher au code
des systèmes (ciel, fissure, œil, environnement, lumière, caméra...).

Unités : mètres. Repère : +Y vers le fond de la scène, +Z vers le haut,
la caméra regarde globalement vers +Y depuis Y négatif.
"""

from types import SimpleNamespace

# ---------------------------------------------------------------------------
#  PARAMÈTRES GÉNÉRAUX
# ---------------------------------------------------------------------------
P = SimpleNamespace(
    nom_projet="L'Observateur",
    seed=1871,

    # --- Animation -----------------------------------------------------------
    fps=24,
    frame_start=1,
    frame_end=600,              # 600 images / 24 fps = 25 secondes

    # --- Résolution ----------------------------------------------------------
    res_x=1920,
    res_y=1080,
    res_percent=100,

    # --- Échelle / implantation ----------------------------------------------
    # Fissure surnaturelle dans le ciel (plan incliné face caméra)
    fissure_centre=(0.0, 3600.0, 1100.0),
    fissure_tilt_deg=7.0,
    fissure_largeur=2150.0,     # étendue horizontale de la déchirure
    fissure_hauteur=660.0,      # ouverture verticale maximale
    fissure_profondeur=90.0,    # épaisseur 3D des lèvres

    # Œil colossal, situé AU-DELÀ de la fissure
    oeil_centre=(0.0, 4650.0, 1100.0),
    oeil_rayon=470.0,
    oeil_y_debut=5200.0,        # position Y avant apparition
    oeil_scale_debut=0.80,

    # Voile de nébuleuse « au-delà »
    nebu_centre=(0.0, 5480.0, 1100.0),
    nebu_largeur=2900.0,
    nebu_hauteur=1300.0,

    # Crête et personnages (premier plan)
    crete_y=-68.0,
    crete_z=11.5,
    humains_ancre=(0.0, -68.0),

    # Domaine volumétrique des nuages principaux
    volume_nuages_centre=(0.0, 2600.0, 1020.0),
    volume_nuages_taille=(7200.0, 2300.0, 980.0),

    # Direction du soleil (vecteur pointant VERS le soleil)
    soleil_direction=(-0.70, -0.22, 0.34),
)

# ---------------------------------------------------------------------------
#  TIMELINE GLOBALE (image, valeur)
# ---------------------------------------------------------------------------
# `darkness`   : 0 = ciel naturel doré, 1 = nuit cosmique oppressante
# `storm`      : masse nuageuse / turbulence
# `ouverture`  : ouverture de la fissure dans les nuages (0 → 1)
# `fissure_em` : intensité d'émission du plasma de la fissure
# `eclairs`    : intensité moyenne des arcs électriques
# `nebuleuse`  : intensité du voile « au-delà »
# `iris_lueur` : lueur interne de l'iris
# `paupieres`  : ouverture des paupières (0 fermé → 1 ouvert)
# `pupille`    : dilatation de la pupille (1 = base)
# `oeil_avance`: progression d'apparition de l'œil (0 caché → 1 en place)
# `gaze_pitch` : angle de regard vers le bas (degrés)
# `gaze_yaw`   : angle de regard horizontal (degrés)
# `sun_energy` : énergie du soleil (W/m²)
# `spot_energy`: puissance du rayon projeté par l'œil (W)
# `campfire`   : intensité du feu de camp (0 → 1)
# `village`    : intensité des lumières du village (0 → 1)
# `fog`        : densité de la brume de vallée (multiplicateur)
# ---------------------------------------------------------------------------
TIMELINE = {
    "darkness":    [(1, 0.00), (70, 0.04), (130, 0.20), (190, 0.46), (250, 0.74),
                    (310, 0.90), (380, 0.98), (460, 1.00), (600, 1.00)],
    "storm":       [(1, 0.10), (90, 0.22), (160, 0.42), (220, 0.66), (290, 0.88),
                    (360, 1.00), (600, 1.00)],
    "ouverture":   [(1, 0.00), (196, 0.00), (222, 0.16), (258, 0.55), (300, 0.88),
                    (340, 1.00), (600, 1.00)],
    "fissure_em":  [(1, 0.0), (202, 0.0), (226, 22.0), (262, 75.0), (310, 130.0),
                    (380, 165.0), (460, 150.0), (530, 175.0), (600, 160.0)],
    "eclairs":     [(1, 0.0), (215, 0.0), (240, 30.0), (300, 55.0), (420, 70.0), (600, 65.0)],
    "nebuleuse":   [(1, 0.0), (230, 0.0), (290, 0.5), (360, 1.0), (460, 1.35), (600, 1.25)],
    "iris_lueur":  [(1, 0.0), (330, 0.0), (372, 2.2), (420, 7.0), (470, 11.0),
                    (520, 14.0), (560, 11.5), (600, 12.5)],
    "paupieres":   [(1, 0.0), (336, 0.0), (366, 0.08), (400, 0.42), (432, 0.86),
                    (452, 1.0), (600, 1.0)],
    "pupille":     [(1, 1.35), (340, 1.35), (410, 1.28), (458, 0.92), (505, 0.80),
                    (548, 1.02), (575, 0.90), (600, 0.96)],
    "oeil_avance": [(1, 0.0), (292, 0.0), (318, 0.12), (370, 0.55), (425, 0.90),
                    (462, 1.0), (600, 1.0)],
    "gaze_pitch":  [(1, 4.0), (300, 4.0), (400, 6.5), (450, 9.5), (492, 13.4),
                    (520, 14.6), (548, 12.9), (575, 13.4), (600, 13.1)],
    "gaze_yaw":    [(1, 0.0), (300, 0.0), (400, 1.6), (438, -1.2), (470, 2.2),
                    (498, -0.6), (524, 1.0), (552, -1.4), (578, 0.5), (600, 0.2)],
    "sun_energy":  [(1, 4.6), (80, 4.2), (140, 3.1), (200, 1.7), (255, 0.60),
                    (310, 0.16), (380, 0.05), (600, 0.03)],
    "spot_energy": [(1, 0.0), (436, 0.0), (468, 1.4e7), (505, 3.0e7), (548, 3.6e7),
                    (600, 3.1e7)],
    "campfire":    [(1, 1.0), (190, 0.95), (232, 0.45), (268, 0.06), (300, 0.0), (600, 0.0)],
    "village":     [(1, 1.0), (165, 1.0), (215, 0.45), (262, 0.05), (300, 0.0), (600, 0.0)],
    "fog":         [(1, 0.55), (160, 0.75), (260, 1.0), (400, 1.25), (600, 1.35)],
    "iris_pulse":  [(1, 0.0), (420, 0.0), (470, 1.0), (520, 0.35), (560, 0.85), (600, 0.5)],
    "compo_expo":  [(1, 0.35), (120, 0.30), (230, 0.15), (320, 0.10), (460, 0.15), (600, 0.18)],
}

# ---------------------------------------------------------------------------
#  CAMÉRA CINÉMATOGRAPHIQUE (image, position, cible, focale mm)
# ---------------------------------------------------------------------------
CAMERA_KEYS = [
    #  frame, position (x, y, z),          cible (x, y, z),       focale
    (1,   (0.0, -128.0, 25.0),   (0.0, 700.0, 70.0),    24.0),
    (100, (0.0, -120.0, 24.0),   (0.0, 900.0, 82.0),    24.5),
    (200, (0.0, -112.0, 23.0),   (0.0, 1200.0, 98.0),   25.0),
    (300, (0.0, -100.0, 21.5),   (0.0, 1800.0, 90.0),   26.0),
    (390, (-4.0, -92.0, 22.0),   (0.0, 2800.0, 560.0),  27.5),
    (470, (-6.0, -84.0, 23.5),   (0.0, 3400.0, 980.0),  30.0),
    (540, (2.0, -70.0, 25.0),    (0.0, 3700.0, 1080.0), 33.0),
    (600, (12.0, -56.0, 27.0),   (0.0, 3800.0, 1100.0), 36.0),
]

# ---------------------------------------------------------------------------
#  RENDU / QUALITÉ
# ---------------------------------------------------------------------------
# Presets appliqués par render.apply_quality(). La scène est livrée en
# « final_still » (1920x1080, Cycles, haute qualité). Le preset « animation »
# adapte la charge à la machine (4 cœurs CPU, pas de GPU) tout en conservant
# 1920x1080 / 24 fps / 600 images.
RENDER_PRESETS = {
    "final_still": dict(
        samples=96, adaptive=0.02, res_percent=100, bounces=5, volume_bounces=1,
        volume_step=2.5, volume_max_steps=96, denoise=True, motion_blur=False,
        volumes=True, samples_min=16,
    ),
    "preview": dict(
        samples=24, adaptive=0.06, res_percent=50, bounces=3, volume_bounces=1,
        volume_step=6.0, volume_max_steps=40, denoise=True, motion_blur=False,
        volumes=True, samples_min=8,
    ),
    "animation": dict(
        samples=14, adaptive=0.08, res_percent=100, bounces=3, volume_bounces=0,
        volume_step=10.0, volume_max_steps=32, denoise=True, motion_blur=False,
        volumes=False, samples_min=6,
    ),
}

# Dossiers (relatifs à la racine du projet)
DIRS = SimpleNamespace(
    blend="blend",
    stills="outputs/stills",
    video="outputs/video",
    contact="outputs/contact_sheets",
    frames="outputs/frames",
)
