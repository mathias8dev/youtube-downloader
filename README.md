# YouTube Downloader

Téléchargeur de vidéos YouTube en qualité maximale. Supporte les vidéos individuelles, les chaînes complètes et les playlists.

Disponible en **ligne de commande** et en **interface graphique**.

## Prérequis

- Python 3.8+
- FFmpeg (pour la fusion vidéo/audio et la conversion)

### Installation de FFmpeg

**Ubuntu/Debian:**
```bash
sudo apt install ffmpeg
```

**Arch Linux:**
```bash
sudo pacman -S ffmpeg
```

**macOS:**
```bash
brew install ffmpeg
```

## Installation

```bash
cd youtube-downloader

# Créer l'environnement virtuel
python3 -m venv venv

# Activer l'environnement
source venv/bin/activate  # Linux/macOS
# ou: venv\Scripts\activate  # Windows

# Installer les dépendances
pip install -r requirements.txt
```

## Interface Graphique

Lancer l'interface graphique :

```bash
source venv/bin/activate
python gui.py
```

L'interface permet de :
- Coller une URL YouTube
- Choisir le dossier de sortie via un sélecteur de fichiers
- Sélectionner le mode (vidéo, chaîne, playlist)
- Configurer le nombre de segments parallèles
- Activer/désactiver les sous-titres et miniatures
- Suivre la progression en temps réel

## Ligne de Commande

### Télécharger une vidéo

```bash
python downloader.py https://www.youtube.com/watch?v=VIDEO_ID
```

### Télécharger dans un dossier spécifique

```bash
python downloader.py https://www.youtube.com/watch?v=VIDEO_ID -o ~/Videos
```

### Télécharger toute une chaîne YouTube

```bash
python downloader.py https://www.youtube.com/@ChannelName/videos --channel
```

### Limiter le nombre de vidéos

```bash
python downloader.py https://www.youtube.com/@ChannelName/videos --channel --limit 10
```

### Télécharger une playlist

```bash
python downloader.py "https://www.youtube.com/playlist?list=PLAYLIST_ID" --playlist
```

### Voir les formats disponibles

```bash
python downloader.py https://www.youtube.com/watch?v=VIDEO_ID --list-formats
```

## Options

| Option | Description |
|--------|-------------|
| `-o, --output` | Dossier de destination (défaut: `./downloads`) |
| `-c, --channel` | Mode chaîne: télécharge toutes les vidéos |
| `-p, --playlist` | Mode playlist: télécharge toute la playlist |
| `-l, --limit` | Limite le nombre de vidéos (chaîne/playlist) |
| `-f, --list-formats` | Liste les formats sans télécharger |
| `-n, --fragments` | Nombre de segments parallèles (défaut: 4, max: 16) |

## Téléchargement multi-segments

Le script utilise le téléchargement multi-segments (comme XDM) pour accélérer les téléchargements. Chaque vidéo est divisée en fragments téléchargés simultanément puis fusionnés.

```bash
# Télécharger avec 8 segments parallèles (plus rapide)
python downloader.py "URL" -n 8

# Télécharger avec 16 segments (vitesse maximale)
python downloader.py "URL" -n 16
```

> **Note**: Au-delà de 16 segments, les gains sont marginaux et peuvent causer des erreurs.

## Fonctionnalités

- Téléchargement en qualité maximale (4K si disponible)
- Fusion automatique vidéo + audio
- Téléchargement des sous-titres (FR/EN)
- Téléchargement des miniatures
- Archive pour éviter les doublons
- Ajout des métadonnées

## Structure des fichiers téléchargés

Chaque vidéo a son propre dossier contenant tous ses fichiers :

```
downloads/
├── .downloaded_videos.txt              # Archive des vidéos téléchargées
│
├── Titre de la vidéo [VIDEO_ID]/       # Vidéo simple
│   ├── Titre de la vidéo [VIDEO_ID].mp4
│   ├── Titre de la vidéo [VIDEO_ID].fr.srt
│   ├── Titre de la vidéo [VIDEO_ID].en.srt
│   └── Titre de la vidéo [VIDEO_ID].webp
│
└── NomChaîne/                          # Pour les chaînes
    ├── Video 1 [ID1]/
    │   ├── Video 1 [ID1].mp4
    │   └── Video 1 [ID1].fr.srt
    └── Video 2 [ID2]/
        ├── Video 2 [ID2].mp4
        └── Video 2 [ID2].fr.srt
```
