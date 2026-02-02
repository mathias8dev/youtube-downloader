#!/usr/bin/env python3
"""
YouTube Video Downloader
Télécharge des vidéos YouTube en qualité maximale.
Supporte les vidéos individuelles et les chaînes complètes.
"""

import argparse
import os
import sys
from pathlib import Path

try:
    import yt_dlp
except ImportError:
    print("Erreur: yt-dlp n'est pas installé.")
    print("Installez-le avec: pip install yt-dlp")
    sys.exit(1)


def get_best_quality_options(output_dir: str, filename_template: str = None, concurrent_fragments: int = 4) -> dict:
    """Retourne les options yt-dlp pour la meilleure qualité."""

    if filename_template is None:
        # Dossier par vidéo : tous les fichiers (vidéo, sous-titres, miniature) regroupés
        filename_template = "%(title)s [%(id)s]/%(title)s [%(id)s].%(ext)s"

    return {
        # Format: meilleure vidéo + meilleur audio, fusionnés
        "format": "bestvideo[ext=mp4]+bestaudio[ext=m4a]/bestvideo+bestaudio/best",

        # Fusionner en MP4
        "merge_output_format": "mp4",

        # Dossier et nom de sortie
        "outtmpl": os.path.join(output_dir, filename_template),

        # Téléchargement multi-segments (comme XDM)
        "concurrent_fragment_downloads": concurrent_fragments,

        # Postprocesseurs
        "postprocessors": [
            {
                "key": "FFmpegVideoConvertor",
                "preferedformat": "mp4",
            },
            {
                "key": "FFmpegMetadata",
                "add_metadata": True,
            },
        ],

        # Options diverses
        "ignoreerrors": True,  # Continuer même si une vidéo échoue
        "no_warnings": False,
        "quiet": False,
        "no_color": False,

        # Progression
        "progress_hooks": [progress_hook],

        # Télécharger les sous-titres si disponibles
        "writesubtitles": True,
        "writeautomaticsub": True,
        "subtitleslangs": ["fr", "en"],
        "subtitlesformat": "srt",

        # Télécharger la miniature
        "writethumbnail": True,

        # Éviter de re-télécharger
        "download_archive": os.path.join(output_dir, ".downloaded_videos.txt"),
    }


def progress_hook(d: dict):
    """Affiche la progression du téléchargement."""
    if d["status"] == "downloading":
        percent = d.get("_percent_str", "N/A")
        speed = d.get("_speed_str", "N/A")
        eta = d.get("_eta_str", "N/A")
        print(f"\r  Téléchargement: {percent} | Vitesse: {speed} | ETA: {eta}", end="", flush=True)
    elif d["status"] == "finished":
        print(f"\n  Terminé: {d['filename']}")


def download_video(url: str, output_dir: str, fragments: int = 4):
    """Télécharge une seule vidéo YouTube."""
    print(f"\n{'='*60}")
    print(f"Téléchargement de la vidéo: {url}")
    print(f"Dossier de sortie: {output_dir}")
    print(f"Segments parallèles: {fragments}")
    print(f"{'='*60}\n")

    Path(output_dir).mkdir(parents=True, exist_ok=True)

    options = get_best_quality_options(output_dir, concurrent_fragments=fragments)

    with yt_dlp.YoutubeDL(options) as ydl:
        try:
            # Extraire les infos d'abord
            info = ydl.extract_info(url, download=False)
            if info:
                print(f"Titre: {info.get('title', 'Inconnu')}")
                print(f"Durée: {info.get('duration_string', 'Inconnue')}")
                print(f"Résolution max: {info.get('resolution', 'Inconnue')}")
                print()

            # Télécharger
            ydl.download([url])
            print("\n✓ Téléchargement terminé avec succès!")

        except Exception as e:
            print(f"\n✗ Erreur lors du téléchargement: {e}")
            return False

    return True


def download_channel(channel_url: str, output_dir: str, limit: int = None, fragments: int = 4):
    """Télécharge toutes les vidéos d'une chaîne YouTube."""
    print(f"\n{'='*60}")
    print(f"Téléchargement de la chaîne: {channel_url}")
    print(f"Dossier de sortie: {output_dir}")
    print(f"Segments parallèles: {fragments}")
    if limit:
        print(f"Limite: {limit} vidéos")
    print(f"{'='*60}\n")

    Path(output_dir).mkdir(parents=True, exist_ok=True)

    # Template : Chaîne > Dossier vidéo > fichiers
    filename_template = "%(channel)s/%(title)s [%(id)s]/%(title)s [%(id)s].%(ext)s"
    options = get_best_quality_options(output_dir, filename_template, concurrent_fragments=fragments)

    if limit:
        options["playlistend"] = limit

    with yt_dlp.YoutubeDL(options) as ydl:
        try:
            # Extraire les infos de la chaîne
            print("Récupération des informations de la chaîne...")
            info = ydl.extract_info(channel_url, download=False)

            if info:
                channel_name = info.get("channel", info.get("uploader", "Inconnu"))
                video_count = info.get("playlist_count", len(info.get("entries", [])))
                print(f"Chaîne: {channel_name}")
                print(f"Nombre de vidéos: {video_count}")
                print()

                # Confirmation
                response = input(f"Voulez-vous télécharger ces vidéos? (o/n): ")
                if response.lower() not in ["o", "oui", "y", "yes"]:
                    print("Téléchargement annulé.")
                    return False

            # Télécharger
            ydl.download([channel_url])
            print("\n✓ Téléchargement de la chaîne terminé!")

        except Exception as e:
            print(f"\n✗ Erreur lors du téléchargement: {e}")
            return False

    return True


def download_playlist(playlist_url: str, output_dir: str, limit: int = None, fragments: int = 4):
    """Télécharge toutes les vidéos d'une playlist YouTube."""
    print(f"\n{'='*60}")
    print(f"Téléchargement de la playlist: {playlist_url}")
    print(f"Dossier de sortie: {output_dir}")
    print(f"Segments parallèles: {fragments}")
    if limit:
        print(f"Limite: {limit} vidéos")
    print(f"{'='*60}\n")

    Path(output_dir).mkdir(parents=True, exist_ok=True)

    # Template : Playlist > Dossier vidéo > fichiers
    filename_template = "%(playlist_title)s/%(playlist_index)s - %(title)s [%(id)s]/%(playlist_index)s - %(title)s [%(id)s].%(ext)s"
    options = get_best_quality_options(output_dir, filename_template, concurrent_fragments=fragments)

    if limit:
        options["playlistend"] = limit

    with yt_dlp.YoutubeDL(options) as ydl:
        try:
            ydl.download([playlist_url])
            print("\n✓ Téléchargement de la playlist terminé!")
        except Exception as e:
            print(f"\n✗ Erreur lors du téléchargement: {e}")
            return False

    return True


def list_formats(url: str):
    """Liste tous les formats disponibles pour une vidéo."""
    print(f"\nFormats disponibles pour: {url}\n")

    options = {
        "listformats": True,
        "quiet": True,
    }

    with yt_dlp.YoutubeDL(options) as ydl:
        ydl.download([url])


def main():
    parser = argparse.ArgumentParser(
        description="Téléchargeur de vidéos YouTube en qualité maximale",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Exemples:
  # Télécharger une vidéo
  python downloader.py https://www.youtube.com/watch?v=VIDEO_ID

  # Télécharger une vidéo dans un dossier spécifique
  python downloader.py https://www.youtube.com/watch?v=VIDEO_ID -o ~/Videos

  # Télécharger toute une chaîne
  python downloader.py https://www.youtube.com/@ChannelName/videos --channel

  # Télécharger les 10 dernières vidéos d'une chaîne
  python downloader.py https://www.youtube.com/@ChannelName/videos --channel --limit 10

  # Télécharger une playlist
  python downloader.py https://www.youtube.com/playlist?list=PLAYLIST_ID --playlist

  # Lister les formats disponibles
  python downloader.py https://www.youtube.com/watch?v=VIDEO_ID --list-formats
        """
    )

    parser.add_argument(
        "url",
        help="URL de la vidéo, chaîne ou playlist YouTube"
    )

    parser.add_argument(
        "-o", "--output",
        default="./downloads",
        help="Dossier de sortie (défaut: ./downloads)"
    )

    parser.add_argument(
        "-c", "--channel",
        action="store_true",
        help="Télécharger toutes les vidéos d'une chaîne"
    )

    parser.add_argument(
        "-p", "--playlist",
        action="store_true",
        help="Télécharger toutes les vidéos d'une playlist"
    )

    parser.add_argument(
        "-l", "--limit",
        type=int,
        default=None,
        help="Nombre maximum de vidéos à télécharger (pour chaîne/playlist)"
    )

    parser.add_argument(
        "-f", "--list-formats",
        action="store_true",
        help="Lister les formats disponibles sans télécharger"
    )

    parser.add_argument(
        "-n", "--fragments",
        type=int,
        default=4,
        help="Nombre de segments téléchargés en parallèle (défaut: 4, max recommandé: 16)"
    )

    args = parser.parse_args()

    # Convertir en chemin absolu
    output_dir = os.path.abspath(args.output)

    if args.list_formats:
        list_formats(args.url)
    elif args.channel:
        download_channel(args.url, output_dir, args.limit, args.fragments)
    elif args.playlist:
        download_playlist(args.url, output_dir, args.limit, args.fragments)
    else:
        download_video(args.url, output_dir, args.fragments)


if __name__ == "__main__":
    main()
