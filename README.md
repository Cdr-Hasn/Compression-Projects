# Compression Projects

Application de bureau (Python / Tkinter) de **compression optimale** avec
**décompression** : texte, image, audio et vidéo.

Le programme essaie toutes les techniques applicables au fichier, garde les
meilleures, les **combine en cascade** pour atteindre **≥ 70 % de réduction**,
puis restaure le fichier d'origine depuis l'archive `.bin`.

---

## Aperçu

| Image | Vidéo (Facebook 720p) | Vidéo (Lensa 1080p) |
|---|---|---|
| ![Résultat image](capture/resultat%20image.png) | ![Résultat vidéo Facebook](capture/resultat%20video%20facebook.png) | ![Résultat vidéo Lensa](capture/resultat%20video%20lensa.png) |

Interface « studio » à palette bleu violacé : en-tête dégradé, cartes et
boutons arrondis, onglets en pastilles, journal d'exécution et barre de
progression.

---

## Captures d'écran (fonctionnement et résultats)

Cliquez sur une image pour l'agrandir.

**Texte**

![TexteCompression1](capture/TexteCompression1.PNG)

![TexteCompression2](capture/TexteCompression2.PNG)

**Image**

![ImageCompression1](capture/ImageCompression1.PNG)

![ImageCompression2](capture/ImageCompression2.PNG)

**Vidéo**

![VidéoCompression1](capture/Vid%C3%A9oCompression1.PNG)

![VidéoCompression2](capture/Vid%C3%A9oCompression2.PNG)

![VidéoCompression3](capture/Vid%C3%A9oCompression3.PNG)

---

## Fonctionnalités

- **COMPRIMER (optimal)** : teste toutes les techniques, classe les résultats
  et combine les meilleures (cascade) pour viser ≥ 70 % de réduction.
- **DÉCOMPRESSER (.bin)** : restaure le fichier depuis une archive `.bin`.
- **Glisser-déposer** : déposez un fichier depuis l'explorateur.
- Onglets : 📄 Texte | 🖼️ Image | 🎵 Audio | 🎬 Vidéo.
- Raccourcis : `Ctrl+O` (parcourir), `F5` (compresser).

### Extensions texte prises en charge

`.txt .html .htm .json .xml .md .csv .log .py .js .css .ini .cfg .yml .yaml .sql .tex`

---

## Contraintes qualité

- Techniques avec perte acceptées seulement si **PSNR ≥ 35 dB** et **SSIM ≥ 0.95**
- Objectif **≥ 70 % de réduction**
- Sortie **toujours en `.bin`** (dossier `fichier_bin/`)
- Fichiers restaurés dans `fichier_restaure/`

---

## Installation

Prérequis :

- **Python 3.12+** (développé et testé avec Python 3.14)
- **ffmpeg** dans le `PATH` (image / audio / vidéo avec perte)
- **7-Zip** dans le `PATH` (technique `7-zip`)

Dépendances Python :

```bash
pip install -r requirements.txt
```

| Paquet | Rôle |
|---|---|
| numpy | métriques MSE / PSNR |
| pillow + pillow-avif-plugin | images, AVIF |
| scikit-image | SSIM |
| soundfile | lecture audio |
| brotli, lz4 | techniques de compression |
| tkinterdnd2 | glisser-déposer |

---

## Lancement

Windows :

```bat
cd test-c
lancer.bat
```

Linux / macOS :

```bash
cd test-c
python3 mini_desktop.py
```

---

## Structure du projet

| Fichier | Rôle |
|---|---|
| `mini_desktop.py` | interface graphique (thème, onglets, boutons arrondis, journal) |
| `moteur.py` | moteur : techniques générales, combinaisons, métriques, `.bin` |
| `techniques.py` | liste des techniques disponibles |
| `techniques_perte.py` | techniques avec perte via ffmpeg / Pillow |
| `requirements.txt` | dépendances Python |
| `lancer.bat` | lanceur Windows (ajoute ffmpeg et 7-Zip au `PATH`) |
| `capture/` | captures d'écran du fonctionnement et des résultats |
| `test/` | fichier de test image |

---

## Techniques

| Type | Techniques |
|---|---|
| Générales (sans perte) | zlib, bzip2, xz, brotli, LZ4, 7-zip |
| Image (avec perte) | AVIF, JPEG-XL, PNG-8, DjVu |
| Audio (avec perte) | opus, WMA, AC-3, DTS, AMR |
| Vidéo (avec perte) | H265, VP9, VP8, AVIF/AV1 |
| Combinaison | meilleures techniques + brotli / xz / zlib |

Les techniques avec perte sont mesurées (MSE / PSNR / SSIM) avant d'être
retenues ; celles qui ne respectent pas les seuils sont écartées.

---

## Affichage

Le programme affiche :

- les **techniques utilisées** (chaîne de compression),
- le **classement** des meilleures combinaisons,
- les **métriques** MSE / PSNR / SSIM,
- le taux de compression et la réduction,
- le temps écoulé et le chemin du `.bin`.

---

## Garde-fou gros fichiers

- Au-delà de 30 Mo : techniques rapides uniquement (brotli quality=4, LZ4, zlib),
  pas de combinaison, pas de 7-zip/xz. Évite le crash sur les gros WAV (71 Mo testé).
- Vidéo : test sur 2 s en 480p, presets ultrafast/realtime, timeout 20 s par codec,
  arrêt anticipé dès 2 techniques valides. Vidéo 1080p 79 Mo traitée en ~19 s.

---

## Résultats mesurés

| Type | Technique | Réduction | Qualité |
|---|---|---|---|
| Texte `.html` | brotli | 98,3 % | lossless |
| Image | JPEG-XL | 98,6 % | PSNR 49 dB, SSIM 0,993 |
| Audio | opus+brotli | 94,5 % | PSNR 55 dB, SSIM 0,999 |
| Vidéo | AVIF+brotli | 85,9 % | PSNR 42 dB, SSIM 0,999 |
| Gros WAV 71 Mo | brotli | 8,1 % | lossless (rapide, pas de crash) |

Test vidéo réel (Lensa, 79 Mo, 1080p) : H265+brotli → 0,09 % de la taille
originale, PSNR 40,7 dB, SSIM 0,9977 ; décompression restaurée en `.webm`.

---

## Remarques

- `DTS` : ffmpeg ne fournit pas d'encodeur DTS (décodeur uniquement), la
  technique est donc ignorée automatiquement ; les autres restent utilisées.
- La décompression restitue les données du codec avec perte telles quelles
  (`.webm` pour la vidéo, `.ogg` pour l'audio, `.png` pour l'image).
