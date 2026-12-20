# L'Observateur — scène Blender cinématographique d'horreur cosmique

> *Un ciel naturel. Puis le ciel s'assombrit. Une fissure surnaturelle se déchire dans les nuages.
> Derrière la fracture, un œil colossal et organique s'éveille… et abaisse son regard sur le monde et les hommes.*

Scène 3D complète générée **entièrement en Python (`bpy`)** pour **Blender 5.3.1**, pensée comme un
plan-séquence de **25 secondes (600 images, 24 fps, 1920×1080)** : géométrie, matériaux procéduraux,
volumes, éclairage évolutif, particules Geometry Nodes, caméra animée, compositing Cycles et
colorimétrie AgX.

![L'Observateur — œil révélé](outputs/stills/heros/hero_f0470.png)

---

## 1. Aperçu

| Élément | Fichier |
|---|---|
| Projet Blender final | [`blend/observateur.blend`](blend/observateur.blend) |
| Vidéo 25 s (24 fps, 1920×1080, H.264, ≈ 36 Mo) | [`outputs/video/observateur_25s_1080p.mp4`](outputs/video/observateur_25s_1080p.mp4) |
| Images clés 1920×1080 | [`outputs/stills/heros/`](outputs/stills/heros) |
| Planches-contact | [`planche_heros.jpg`](outputs/contact_sheets/planche_heros.jpg) · [`planche_animation.jpg`](outputs/contact_sheets/planche_animation.jpg) |
| Code source | [`src/observateur/`](src/observateur) |

### Planche-contact de l'animation

![Planche-contact de l'animation](outputs/contact_sheets/planche_animation.jpg)

### Storyboard (images clés)

| Image | Moment | Description |
|---|---|---|
| `hero_f0001.png` | 0,0 s — Ciel naturel | Crête rocheuse, silhouettes humaines, campement, vallée, forêt, village, montagnes, ciel doré. |
| `hero_f0240.png` | 10,0 s — La déchirure | Le ciel s'est assombri ; la fissure s'étire et s'ouvre dans les nuages, plasma et ramifications. |
| `hero_f0330.png` | 13,8 s — L'ouverture | La déchirure est béante, la nébuleuse « au-delà » se révèle, l'Œil commence à émerger. |
| `hero_f0470.png` | 19,6 s — L'Observateur | L'Œil colossal est révélé derrière la fracture, iris ambré radial, pupille dilatée, cornée humide. |
| `hero_f0600.png` | 25,0 s — Le regard | L'Œil abaisse son regard vers les humains, le faisceau balaie la crête, la pupille se contracte. |

---

## 2. Direction artistique

- **Horreur cosmique et monumentalité** : échelle lisible grâce aux silhouettes humaines (≈ 1,8 m)
  placées sur la crête, face au ciel ; l'Œil mesure **1 280 m de diamètre** (rayon 640 m) et flotte à
  ≈ 4,6 km, derrière une fissure de ≈ 2 350 m × 920 m.
- **Ciel naturel → nuit cosmique** : le ciel est pré-calculé en deux cartes HDR équirectangulaires
  (jour doré / nuit étoilée) et mélangé par le paramètre animé `Darkness`.
- **Fissure surnaturelle** : lèvres 3D déchiquetées (profil de 7 points balayé sur un contour à dents
  de scie), roche obsidienne à veines, plasma incandescent magenta/violet/cyan, 11 ramifications
  fractales, 42 éclats de réalité en lévitation, filaments organiques, 6 arcs électriques pulsants.
- **Œil organique** : sclère vascularisée (SSS, vernis humide), iris à relief radial (fibres,
  cryptes, collerette) et shader polaire procédural, pupille à *shape key* animée, cornée
  transparente (transmission, IOR 1,376, reflets), limbe charnu, paupières épaisses rotatives,
  bourrelet orbital et 14 tentacules de chair rayonnant dans la nébuleuse.
- **Monde terrestre** : terrain heightfield non uniforme (dense au premier plan, jusqu'aux montagnes
  enneigées à 9 km), lac réfléchissant, 46 rochers de crête + 70 blocs de vallée, 10 arbres morts
  torturés générés récursivement, cercle de 7 monolithes à runes cyan animées, ≈ 520 conifères
  instanciés, village de 30 maisons + église dont les fenêtres chaudes s'éteignent, 7 humains
  posés + un chien, tente, feu de camp (flammes + braises), lanterne, 14 oiseaux qui fuient.
- **Atmosphère** : voile de nébuleuse pourpre tourbillonnant derrière l'Œil, 4 rayons volumétriques
  additifs, poussières cosmiques, cendres, pluie d'éclats et braises en Geometry Nodes,
  brouillard de vallée et nuages volumétriques (actifs sur GPU / rendu final).
- **Passe v2 « AAA »** : vrais **HDRI Poly Haven** (coucher de soleil / nuit étoilée) mélangés dans
  le monde, **peaux humaines SSS** (pores, rides, teintes), têtes et mains détaillées, **vent** sur
  les tissus, herbe du premier plan, corbeaux animés, papillons nocturnes, puits de pierre, ruines,
  forêt densifiée (900 conifères), et **mouvements organiques** : caméra « handheld », clignements
  et micro-saccades de l'Œil, battements de l'iris, frémissement de la fissure et des éclats,
  vacillement du feu, balancement de la lanterne.

---

## 3. Architecture du code

Chaque système est un module indépendant avec sa fonction `build_*()`, des commentaires en français
et des paramètres centralisés dans `config.py`.

```
animation/
├── build_scene.py            # Point d'entrée : construit toute la scène dans Blender
├── render_still.py           # Rendu d'une image (headless)
├── render_heros.py           # Rendu des images clés 1920×1080
├── render_animation.py       # Rendu de l'animation (reprise possible, 12/24 fps)
├── src/observateur/
│   ├── config.py             # TOUS les paramètres : échelle, timeline, caméra, presets
│   ├── hdri.py               # Vrais HDRI Poly Haven (coucher de soleil / nuit étoilée)
│   ├── utils.py              # Collections, maillages, nœuds, animation (slotted actions 5.x)
│   ├── skyworld.py           # Ciel procédural pré-calculé (NumPy → EXR) + World ultra-léger
│   ├── sky.py                # Volumes de nuages (Cycles), halo de fissure, brume, voile nébuleux
│   ├── fissure.py            # Fissure 3D : lèvres, ramifications, éclats, tentacules, éclairs
│   ├── oeil.py               # Œil colossal : globe, iris, pupille, cornée, paupières, chair
│   ├── environnement.py      # Terrain, lac, rochers, arbres morts, monolithes, forêt, village
│   ├── humains.py            # Personnages procéduraux (peau SSS), campement, feu, lanterne,
│   │                         #   oiseaux, corbeaux, papillons
│   ├── organique.py          # Micro-mouvements : caméra handheld, clignements, battements,
│   │                         #   frémissements de la fissure, vacillement du feu
│   ├── particules.py         # Particules Geometry Nodes (cosmiques, pluie, cendres, braises)
│   ├── eclairage.py          # Soleil, lune, surfaces de fissure, projecteur, rayons additifs
│   ├── camera.py             # Caméra cinématographique + travelling (plan-séquence)
│   ├── animation.py          # Orchestration des keyframes (600 images, 24 fps)
│   ├── compositing.py        # Bloom, Streaks, Lens Distortion, Color Balance, vignette, grain
│   ├── render.py             # Cycles CPU + presets (final_still / preview / animation)
│   └── build.py              # Orchestrateur + sauvegarde .blend
├── scripts/ascii_view.py     # Contrôle qualité texte des rendus (sans affichage)
├── blend/observateur.blend   # Projet Blender final
├── assets/                   # Cartes EXR de ciel (embarquées aussi dans le .blend)
└── outputs/                  # Stills, vidéo, planches-contact
```

### Collections Blender (17)

`00_CAMERA`, `01_CIEL_VOLUMES`, `02_FISSURE`, `03_OEIL`, `04_AU_DELA`, `05_TERRAIN`, `06_EAU`,
`07_ROCHERS_ARBRES`, `08_FORET`, `09_VILLAGE`, `10_RUINES`, `11_HUMAINS`, `12_CAMPEMENT`,
`13_OISEAUX`, `14_PARTICULES`, `15_ECLAIRAGE`, `16_RAYONS_VOLUMETRIQUES`.

### Timeline (24 fps, 600 images)

| Image | Temps | Événement |
|---|---|---|
| 1 | 0,0 s | Ciel naturel doré, village et feu de camp allumés, oiseaux |
| 90 | 3,75 s | Assombrissement progressif, nuages d'orage, oiseaux en fuite |
| 196–340 | 8,2–14,2 s | La fissure s'étire puis s'ouvre ; le voile « au-delà » se dilate |
| 292–462 | 12,2–19,3 s | L'Œil avance depuis la profondeur, grandit, ses paupières s'ouvrent |
| 336–600 | 14–25 s | L'iris s'illumine, la pupille se dilate puis se contracte |
| 400–600 | 16,7–25 s | Le regard s'abaisse vers les humains, le faisceau de l'Œil balaie la crête |

---

## 4. Paramètres modifiables

Tout se règle dans `src/observateur/config.py` :

- `P` : positions/tailles (fissure, œil, voile, crête, domaine nuageux, direction du soleil) ;
- `TIMELINE` : toutes les courbes d'animation `(image, valeur)` — `darkness`, `storm`, `ouverture`,
  `fissure_em`, `eclairs`, `nebuleuse`, `iris_lueur`, `paupieres`, `pupille`, `oeil_avance`,
  `gaze_pitch`, `gaze_yaw`, `sun_energy`, `spot_energy`, `campfire`, `village`, `fog`, `compo_expo` ;
- `CAMERA_KEYS` : position, cible et focale de la caméra ;
- `RENDER_PRESETS` : qualité des rendus.

---

## 5. Reproduction

### Construire la scène

```bash
# En ligne de commande
blender -b -P build_scene.py

# Ou dans une session Blender ouverte (MCP Blender)
exec(compile(open('/config/projects/observateur/build_scene.py').read(),
             '/config/projects/observateur/build_scene.py', 'exec'),
     {'__file__': '/config/projects/observateur/build_scene.py', '__name__': '__main__'})
```

La construction prend ≈ 6–10 s sur le mini-PC (bake des cartes de ciel inclus) et produit
`blend/observateur.blend` (≈ 4 Mo, tout est procédural, aucune texture externe requise).

### Rendre une image

```bash
blender -b blend/observateur.blend -P render_still.py -- \
    --frame 470 --out outputs/stills/test.png --preset preview --res 960x540 --samples 12
```

### Rendre les images clés 1920×1080

```bash
blender -b blend/observateur.blend -P render_heros.py -- --samples 4 --volumes 0
```

### Rendre l'animation

```bash
# 600 images (24 fps) — le plus fidèle, le plus long sur CPU
blender -b blend/observateur.blend -P render_animation.py -- \
    --preset animation --start 1 --end 600 --step 1 --res 384x216 --samples 3 \
    --outdir outputs/frames_anim --renumber 1

# 300 images (12 fps) puis interpolation ffmpeg → 24 fps
blender -b blend/observateur.blend -P render_animation.py -- \
    --preset animation --start 1 --end 599 --step 2 --res 384x216 --samples 3 \
    --outdir outputs/frames_anim --renumber 1
```

---

## 6. Rendu, compositing et colorimétrie

- **Moteur** : Cycles, CPU, débruitage OpenImageDenoise, éclairage direct, 2–4 rebonds.
- **Colorimétrie** : AgX, look *Medium High Contrast*, exposition animée par le compositing.
- **Compositing** (`Compositing_Observateur`, node group 5.x) :
  1. Glare **Bloom** (halo de la fissure, de l'iris et du soleil) ;
  2. Glare **Streaks** (fine traînée anamorphique) ;
  3. **Lens Distortion** (distorsion −0,01, dispersion chromatique 0,012) ;
  4. **Color Balance** lift/gamma/gain (ombres froides, hautes lumières chaudes) ;
  5. **Hue/Saturation** (1,26), **Bright/Contrast** ;
  6. **Exposition** animée (clé sur `compo_expo`) ;
  7. **Vignette** (ellipse + flou + map range) ;
  8. **Grain de pellicule** 4D animé par le temps de scène.
- **Ombres et lumière évolutive** : soleil doré 4,6 → 0,03 W/m², lune froide montante, surfaces
  lumineuses de fissure, projecteur `Oeil_Projecteur` (jusqu'à 3,2 MW), rayons crépusculaires,
  feu de camp et lanterne qui s'éteignent, fenêtres du village et runes animées.

---

## 7. Adaptation à la machine (mini-PC Linux, CPU 4 cœurs)

Machine réelle de production : **Intel i3-8100T (4 cœurs), 18 Go RAM, aucun GPU dédié**,
Blender 5.3.1 dans un conteneur Docker (`linuxserver/blender`), piloté via SSH + MCP Blender.

Mesures et décisions techniques :

| Constat mesuré | Décision |
|---|---|
| World shader à bruits Perlin : ≈ 9 s pour un rendu test 384×216 à 4 éch. | Ciel **pré-calculé** en 2 cartes EXR 512×256 (NumPy vectorisé), Monde à 2 textures + maths |
| Volumes Cycles : ≈ 4–6× le coût d'image | Volumes **construits et configurables** ; désactivés sur CPU pour l'animation, activables (`--volumes 1`) sur GPU |
| EEVEE logiciel (llvmpipe) : 93 s pour une image triviale | Cycles CPU uniquement |
| Coût fixe ≈ 4–6 s/image + coût pixel | Animation rendue en **384×216**, 3 éch., 200 images (8 im/s) → interpolation ffmpeg 24 fps → upscale 1920×1080 |
| Images clés 1920×1080 : plusieurs minutes chacune | 5 images clés en 4 éch. + OIDN, volumes désactivés |

> **Honnêteté technique** : la vidéo livrée est un rendu d'animation **adapté à la puissance CPU**
> (rendu 384×216 à 8 images/s interpolé à 24 fps puis suréchantillonné en 1920×1080 avec ffmpeg,
> sans volumes ni nappes additives, sans débruitage).
> Le `.blend`, lui, est configuré en **1920×1080 / 24 fps / 600 images / Cycles** : sur une machine
> GPU, les mêmes scripts relancés sans compromis (volumes activés, 32–96 échantillons, 24 fps)
> donnent le rendu final haute définition.

---

## 8. Vérifications effectuées

- Construction complète sans erreur sur Blender 5.3.1 (≈ 790 objets, ≈ 140 000 triangles,
  ≈ 40 matériaux, 5 node groups, `.blend` ≈ 4 Mo).
- API spécifiques Blender 5.x vérifiées : `scene.compositing_node_group` (node group de compositing),
  actions par couches (`layers/strips/channelbag`), nœuds Glare à entrées `MENU`, AgX, OIDN.
- Contrôle visuel automatisé par `scripts/ascii_view.py` (luminance + carte de teintes + moyennes
  par région) à chaque itération : calibrage des énergies, du bloom, de la nébuleuse et de l'iris.
- Rendu et inspection des images clés 1 / 230–240 / 330 / 470 / 600.
- Rendu de l'animation complète : 200 images 384×216 (20 min 37 s, ≈ 6,2 s/image) puis encodage
  ffmpeg (minterpolate 8→24 fps, Lanczos 1920×1080, H.264 CRF 18) → vidéo 35,9 Mo,
  1920×1080, 24 fps, 24,8 s (200 images source → 595 images interpolées).
- Contrôle d'images extraites de la vidéo à 2 s / 11 s / 20 s et planches-contact générées.
- `.blend` final réouvert dans Blender via MCP : 788 objets, 17 collections, Cycles 1920×1080,
  24 fps, images 1–600, AgX + « AgX - Medium High Contrast », cartes de ciel emballées.

---

## 9. Limites connues

- Pas de GPU : les volumes de nuages et la dispersion de cornée ne sont pas activés dans la vidéo.
- L'interpolation 8→24 fps de la vidéo peut produire de légers artefacts sur les particules rapides.
- Les personnages sont des silhouettes procédurales stylisées (pas de rig de peau ni de vêtements simulés).

---

## 10. Crédits

- **HDRI de ciel** : [Poly Haven](https://polyhaven.com) (`qwantani_sunset_puresky`,
  `qwantani_night_puresky`), licence **CC0**.
- Scène, shaders, géométrie et code : générés procéduralement dans ce dépôt.

## 11. Licence

Code et scène publiés à des fins de démonstration technique — © 2026 `anonyme-afk`.
