# Guide technique — L'Observateur

Ce document détaille le rôle de chaque module, les conventions de repère, les formules clés
et les mesures de performance réalisées sur le mini-PC de production.

## 1. Repère et échelles

- Unités : mètres. `+Y` = profondeur (vers le fond), `+Z` = haut, caméra du côté `-Y`.
- Crête et humains : `y ≈ -68 m`, `z ≈ 11 m`, hauteur humaine ≈ 1,8 m.
- Fissure : centre `(0, 3600, 1100)`, plan incliné de 7°, ouverture ≈ 2350 m × 920 m.
- Œil : centre `(0, 4650, 1100)`, rayon 640 m (diamètre 1 280 m), situé 1 050 m **derrière** la fissure.
- Voile nébuleux : `y = 5480`, 3 100 m × 1 450 m.
- Domaine volumétrique principal : centre `(0, 2600, 1020)`, taille `7200 × 2300 × 980 m`.
- Montagnes : jusqu'à `y = 9000 m`, sommets ≈ 900 m.

## 2. Modules

| Module | Fonction d'entrée | Rôle |
|---|---|---|
| `hdri.py` | `load_hdri(kind)`, `available()` | Charge/emballe les HDRI Poly Haven 2k (`Linear Rec.709`), utilisés par le Monde avec rotation (`hdri_rotation_deg`) et atténuation (`hdri_strength`) |
| `organique.py` | `apply_all()` | Offsets sur F-Curves existantes : caméra handheld, clignements/micro-saccades de l'Œil, pulsations de l'iris, frémissement de la fissure et des éclats, vacillement du feu, balancement de la lanterne |
| `skyworld.py` | `bake_sky_textures()`, `build_world(scene)` | Cartes HDR équirectangulaires 512×256 générées avec NumPy (`_vnoise`, `_fbm`), emballées dans le `.blend`, mélangées par `Darkness` ; halos solaire et de fissure dynamiques sans bruit |
| `sky.py` | `build_world`, `build_cloud_volumes`, `build_nebula_veil` | Volumes `Principled Volume` : `Vol_Nuages_Principaux` (mask d'ouverture animé `Ouverture`), `Vol_Halo_Fissure`, `Vol_Brume_Vallée` ; voile nébuleux 4D |
| `fissure.py` | `build_fissure` | Contour à dents de scie (`_make_outline`), lèvres 3D (`_build_rim`, profil 7 points), ramifications fractales (`_build_branches`), éclats convexes (`bmesh.ops.convex_hull`), tentacules, éclairs |
| `oeil.py` | `build_eye` | Sclère UV 128×64, iris capillaire 200×46 avec relief radial, pupille à shape key `Dilatation`, cornée (transmission), limbe, paupières rotatives, anneau orbital, 14 tentacules |
| `environnement.py` | `build_environment` | `terrain_height(x, y)` (crête gaussienne, vallée, lac, collines, chaîne ridged), grille non uniforme ≈ 33 k sommets, lac, rochers, arbres morts récursifs, monolithes, puits, ruines, 900 conifères, herbe du premier plan, village 30 maisons + église |
| `humains.py` | `build_humans_system` | 7 personnages procéduraux (tubes + ellipsoïdes, poses articulées, peau SSS avec pores, têtes/mains détaillées, modificateur Wave sur les tissus), chien, tente, feu (flammes émissives), lanterne, 14 oiseaux animés, corbeaux, papillons |
| `particules.py` | `build_particles` | 4 systèmes Geometry Nodes : points aléatoires + dérive `vitesse × Secondes` + turbulence `Noise 4D`, instanciation d'icosphères, matériaux émissifs pilotés |
| `eclairage.py` | `build_lighting`, `build_godrays` | Soleil, lune, 2 surfaces de fissure, `Oeil_Key`, `Oeil_Projecteur`, 2 spots crépusculaires, feu, lanterne, 4 nappes additives |
| `camera.py` | `build_camera` | Quaternions compatibilisés entre clés, focale 24→36 mm, DOF f/8, marqueurs de timeline |
| `animation.py` | `animate_all` | Applique `config.TIMELINE` à tous les nœuds/objets via `U.REGISTRY` |
| `compositing.py` | `build_compositing` | Node group `Compositing_Observateur` (Blender 5.x) |
| `render.py` | `setup_render` | Cycles CPU, OIDN, presets, masquage volumes/nappes selon preset |

## 3. Points d'API Blender 5.3.1 notables

- `scene.node_tree` n'existe plus : le compositing est un **node group** affecté à
  `scene.compositing_node_group`, terminé par un `NodeGroupOutput`.
- Les nœuds `CompositorNodeGlare` exposent leurs réglages comme **sockets d'entrée**
  (`Type`, `Quality`, `Threshold`, `Strength`, `Size`…).
- Les actions sont **par couches** : `action.layers[0].strips[0].channelbag(slot).fcurves`
  (utilisé par `utils.iter_fcurves`).
- `bpy.ops.wm.read_factory_settings()` est refusé par l'add-on MCP : utiliser
  `bpy.ops.wm.read_homefile(use_empty=True)`.
- Le look AgX s'écrit `'AgX - Medium High Contrast'` dans un fichier rechargé
  (et `'Medium High Contrast'` dans certains contextes) : `compositing.py` essaie les variantes.

## 4. Mesures de performance (mini-PC i3-8100T, 4 cœurs, 18 Go, sans GPU)

| Scène | Résolution | Échantillons | Temps |
|---|---|---|---|
| World shader à bruits (avant optimisation) | 384×216 | 4 | 16,3 s |
| World shader pré-calculé + terrain allégé | 384×216 | 4 | 5,7 s |
| Scène complète sans volumes, avec compositing | 480×270 | 5 | ≈ 9–10 s |
| Scène complète sans volumes, avec compositing | 384×216 | 3 | ≈ 6,5 s |
| Image clé finale | 1920×1080 | 4 + OIDN | 83–96 s |
| Volumes actifs (avant allègement) | 480×270 | 4 | 80 s |
| EEVEE logiciel (llvmpipe) | 960×540 | — | 93 s pour une sphère |

## 5. Recette d'équilibrage lumineux

1. Le ciel est fixé par les cartes EXR (palette calibrée par rendu comparatif : espace `sRGB`).
2. L'iris est auto-lumineux (`Iris_Lueur` 0 → 4,3) avec une lumière d'appoint chaude `Oeil_Key`.
3. La fissure reste sous ≈ 7 d'émission pour ne pas noyer l'iris ; le bloom est contenu
   (seuil 1,35, force 0,18).
4. La nébuleuse reste sombre (0,32 max) pour que l'ambre de l'iris ressorte.
5. L'étalonnage compense la dominante bleue : gain (1,10 / 1,00 / 0,88), saturation 1,26.

## 6. Encodage vidéo

- Rendu : 200 images (`--step 3`, soit 8 images/s) en 384×216, 3 éch., sans OIDN.
- Assemblage : `scripts/encode_video.py` (ffmpeg via `imageio-ffmpeg`) :
  `minterpolate=fps=24` → `scale=1920:1080:flags=lanczos` → `unsharp` → H.264 CRF 18.
- Durée finale : 25,0 s, 24 fps, 600 images, 1920×1080, yuv420p, faststart.
