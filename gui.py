#!/usr/bin/env python3
"""
YouTube Video Downloader - Interface Graphique
Supporte les téléchargements parallèles avec historique SQLite
"""

import os
import sys
import threading
import uuid
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

try:
    import yt_dlp
except ImportError:
    messagebox.showerror(
        "Erreur",
        "yt-dlp n'est pas installé.\nInstallez-le avec: pip install yt-dlp"
    )
    sys.exit(1)

from database import db


class DownloadStatus(Enum):
    PENDING = "En attente"
    DOWNLOADING = "Téléchargement"
    PROCESSING = "Traitement"
    COMPLETED = "Terminé"
    ERROR = "Erreur"


@dataclass
class DownloadTask:
    id: str
    db_id: int  # ID dans la base de données
    url: str
    output_dir: str
    mode: str
    fragments: int
    limit: int | None
    subtitles: bool
    thumbnail: bool
    status: DownloadStatus = DownloadStatus.PENDING
    progress: float = 0.0
    title: str = ""
    speed: str = ""
    eta: str = ""
    error: str = ""
    downloaded_path: str = ""
    filesize: int = 0


class YouTubeDownloaderGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("YouTube Downloader")
        self.root.geometry("950x750")
        self.root.resizable(True, True)

        # Variables
        self.url_var = tk.StringVar()
        self.output_var = tk.StringVar(value=os.path.expanduser("~/Downloads"))
        self.mode_var = tk.StringVar(value="video")
        self.fragments_var = tk.IntVar(value=4)
        self.limit_var = tk.StringVar(value="")
        self.subtitles_var = tk.BooleanVar(value=True)
        self.thumbnail_var = tk.BooleanVar(value=True)
        self.search_var = tk.StringVar()

        # Liste des tâches actives
        self.tasks: dict[str, DownloadTask] = {}
        self.tasks_lock = threading.Lock()

        self.create_widgets()
        self.load_history()

    def create_widgets(self):
        # Notebook (onglets)
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill="both", expand=True, padx=10, pady=10)

        # Onglet Téléchargement
        download_tab = ttk.Frame(self.notebook, padding="10")
        self.notebook.add(download_tab, text="Téléchargement")

        # Onglet Historique
        history_tab = ttk.Frame(self.notebook, padding="10")
        self.notebook.add(history_tab, text="Historique")

        self.create_download_tab(download_tab)
        self.create_history_tab(history_tab)

        # Rafraîchir l'affichage périodiquement
        self.refresh_display()

    def create_download_tab(self, parent):
        parent.columnconfigure(0, weight=1)

        # === Section Ajout ===
        add_frame = ttk.LabelFrame(parent, text="Nouveau téléchargement", padding="10")
        add_frame.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        add_frame.columnconfigure(1, weight=1)

        # URL
        ttk.Label(add_frame, text="URL:").grid(row=0, column=0, sticky="w", pady=5, padx=(0, 10))
        url_frame = ttk.Frame(add_frame)
        url_frame.grid(row=0, column=1, columnspan=2, sticky="ew", pady=5)
        url_frame.columnconfigure(0, weight=1)

        self.url_entry = ttk.Entry(url_frame, textvariable=self.url_var, font=("", 10))
        self.url_entry.grid(row=0, column=0, sticky="ew")
        ttk.Button(url_frame, text="Coller", command=self.paste_url, width=8).grid(row=0, column=1, padx=(5, 0))

        # Dossier de sortie
        ttk.Label(add_frame, text="Dossier:").grid(row=1, column=0, sticky="w", pady=5, padx=(0, 10))
        output_frame = ttk.Frame(add_frame)
        output_frame.grid(row=1, column=1, columnspan=2, sticky="ew", pady=5)
        output_frame.columnconfigure(0, weight=1)

        self.output_entry = ttk.Entry(output_frame, textvariable=self.output_var, font=("", 10))
        self.output_entry.grid(row=0, column=0, sticky="ew")
        ttk.Button(output_frame, text="Parcourir...", command=self.browse_output).grid(row=0, column=1, padx=(5, 0))

        # Options sur une ligne
        options_frame = ttk.Frame(add_frame)
        options_frame.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(10, 5))

        ttk.Label(options_frame, text="Mode:").pack(side="left", padx=(0, 5))
        ttk.Radiobutton(options_frame, text="Vidéo", variable=self.mode_var, value="video").pack(side="left", padx=(0, 10))
        ttk.Radiobutton(options_frame, text="Chaîne", variable=self.mode_var, value="channel").pack(side="left", padx=(0, 10))
        ttk.Radiobutton(options_frame, text="Playlist", variable=self.mode_var, value="playlist").pack(side="left", padx=(0, 20))

        ttk.Label(options_frame, text="Segments:").pack(side="left", padx=(0, 5))
        ttk.Spinbox(options_frame, from_=1, to=16, textvariable=self.fragments_var, width=5).pack(side="left", padx=(0, 20))

        ttk.Label(options_frame, text="Limite:").pack(side="left", padx=(0, 5))
        ttk.Entry(options_frame, textvariable=self.limit_var, width=8).pack(side="left", padx=(0, 20))

        ttk.Checkbutton(options_frame, text="Sous-titres", variable=self.subtitles_var).pack(side="left", padx=(0, 10))
        ttk.Checkbutton(options_frame, text="Miniature", variable=self.thumbnail_var).pack(side="left")

        # Bouton Ajouter
        ttk.Button(
            add_frame, text="Ajouter à la file", command=self.add_download, style="Accent.TButton"
        ).grid(row=3, column=0, columnspan=3, pady=(15, 5), sticky="ew")

        # === Section Liste des téléchargements ===
        list_frame = ttk.LabelFrame(parent, text="File de téléchargement", padding="10")
        list_frame.grid(row=1, column=0, sticky="nsew", pady=(0, 10))
        list_frame.columnconfigure(0, weight=1)
        list_frame.rowconfigure(0, weight=1)
        parent.rowconfigure(1, weight=1)

        # Treeview pour la liste
        columns = ("title", "status", "progress", "speed", "eta")
        self.tree = ttk.Treeview(list_frame, columns=columns, show="headings", selectmode="extended")

        self.tree.heading("title", text="Titre / URL")
        self.tree.heading("status", text="Statut")
        self.tree.heading("progress", text="Progression")
        self.tree.heading("speed", text="Vitesse")
        self.tree.heading("eta", text="ETA")

        self.tree.column("title", width=350, minwidth=200)
        self.tree.column("status", width=100, minwidth=80)
        self.tree.column("progress", width=100, minwidth=80)
        self.tree.column("speed", width=100, minwidth=80)
        self.tree.column("eta", width=80, minwidth=60)

        scrollbar = ttk.Scrollbar(list_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)

        self.tree.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")

        self.tree.bind("<Double-1>", self.on_double_click)

        # Tags pour les couleurs
        self.tree.tag_configure("pending", foreground="gray")
        self.tree.tag_configure("downloading", foreground="blue")
        self.tree.tag_configure("processing", foreground="orange")
        self.tree.tag_configure("completed", foreground="green")
        self.tree.tag_configure("error", foreground="red")

        # Boutons de contrôle
        control_frame = ttk.Frame(list_frame)
        control_frame.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(10, 0))

        ttk.Button(control_frame, text="Supprimer sélection", command=self.remove_selected).pack(side="left", padx=(0, 10))
        ttk.Button(control_frame, text="Vider terminés", command=self.clear_completed).pack(side="left", padx=(0, 10))
        ttk.Button(control_frame, text="Ouvrir dossier", command=self.open_output_folder).pack(side="right")

        # Barre de statut
        status_frame = ttk.Frame(parent)
        status_frame.grid(row=2, column=0, sticky="ew")

        self.status_label = ttk.Label(status_frame, text="Prêt", foreground="gray")
        self.status_label.pack(side="left")

        self.count_label = ttk.Label(status_frame, text="0 en cours | 0 terminés", foreground="gray")
        self.count_label.pack(side="right")

        style = ttk.Style()
        style.configure("Accent.TButton", font=("", 10, "bold"))

    def create_history_tab(self, parent):
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(1, weight=1)

        # Barre de recherche et filtres
        search_frame = ttk.Frame(parent)
        search_frame.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        search_frame.columnconfigure(1, weight=1)

        ttk.Label(search_frame, text="Rechercher:").grid(row=0, column=0, padx=(0, 10))
        search_entry = ttk.Entry(search_frame, textvariable=self.search_var)
        search_entry.grid(row=0, column=1, sticky="ew", padx=(0, 10))
        search_entry.bind("<Return>", lambda e: self.search_history())

        ttk.Button(search_frame, text="Rechercher", command=self.search_history).grid(row=0, column=2, padx=(0, 10))
        ttk.Button(search_frame, text="Actualiser", command=self.load_history).grid(row=0, column=3)

        # Treeview historique
        history_frame = ttk.Frame(parent)
        history_frame.grid(row=1, column=0, sticky="nsew")
        history_frame.columnconfigure(0, weight=1)
        history_frame.rowconfigure(0, weight=1)

        columns = ("id", "title", "status", "size", "date")
        self.history_tree = ttk.Treeview(history_frame, columns=columns, show="headings", selectmode="extended")

        self.history_tree.heading("id", text="ID")
        self.history_tree.heading("title", text="Titre")
        self.history_tree.heading("status", text="Statut")
        self.history_tree.heading("size", text="Taille")
        self.history_tree.heading("date", text="Date")

        self.history_tree.column("id", width=50, minwidth=40)
        self.history_tree.column("title", width=400, minwidth=200)
        self.history_tree.column("status", width=80, minwidth=60)
        self.history_tree.column("size", width=80, minwidth=60)
        self.history_tree.column("date", width=150, minwidth=100)

        scrollbar = ttk.Scrollbar(history_frame, orient="vertical", command=self.history_tree.yview)
        self.history_tree.configure(yscrollcommand=scrollbar.set)

        self.history_tree.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")

        self.history_tree.bind("<Double-1>", self.on_history_double_click)

        # Tags pour les couleurs
        self.history_tree.tag_configure("completed", foreground="green")
        self.history_tree.tag_configure("error", foreground="red")
        self.history_tree.tag_configure("downloading", foreground="blue")

        # Boutons
        btn_frame = ttk.Frame(parent)
        btn_frame.grid(row=2, column=0, sticky="ew", pady=(10, 0))

        ttk.Button(btn_frame, text="Retélécharger", command=self.redownload_selected).pack(side="left", padx=(0, 10))
        ttk.Button(btn_frame, text="Ouvrir dossier", command=self.open_history_folder).pack(side="left", padx=(0, 10))
        ttk.Button(btn_frame, text="Supprimer de l'historique", command=self.delete_from_history).pack(side="left", padx=(0, 10))
        ttk.Button(btn_frame, text="Vider l'historique", command=self.clear_history).pack(side="right")

        # Stats
        self.stats_label = ttk.Label(parent, text="", foreground="gray")
        self.stats_label.grid(row=3, column=0, sticky="w", pady=(10, 0))
        self.update_stats()

    def load_history(self):
        """Charge l'historique depuis la base de données"""
        for item in self.history_tree.get_children():
            self.history_tree.delete(item)

        records = db.get_history(limit=200)
        for record in records:
            size_str = self.format_size(record.filesize) if record.filesize else "-"
            date_str = record.started_at.strftime("%Y-%m-%d %H:%M")
            title = record.title if record.title else record.url[:50] + "..."

            tag = record.status if record.status in ["completed", "error", "downloading"] else ""

            self.history_tree.insert("", "end", iid=str(record.id), values=(
                record.id,
                title,
                record.status,
                size_str,
                date_str
            ), tags=(tag,))

        self.update_stats()

    def search_history(self):
        """Recherche dans l'historique"""
        query = self.search_var.get().strip()
        if not query:
            self.load_history()
            return

        for item in self.history_tree.get_children():
            self.history_tree.delete(item)

        records = db.search_history(query)
        for record in records:
            size_str = self.format_size(record.filesize) if record.filesize else "-"
            date_str = record.started_at.strftime("%Y-%m-%d %H:%M")
            title = record.title if record.title else record.url[:50] + "..."
            tag = record.status if record.status in ["completed", "error", "downloading"] else ""

            self.history_tree.insert("", "end", iid=str(record.id), values=(
                record.id,
                title,
                record.status,
                size_str,
                date_str
            ), tags=(tag,))

    def update_stats(self):
        """Met à jour les statistiques"""
        stats = db.get_stats()
        size_str = self.format_size(stats["total_size"])
        self.stats_label.config(
            text=f"Total: {stats['total']} | Terminés: {stats['completed']} | Erreurs: {stats['errors']} | Taille totale: {size_str}"
        )

    def format_size(self, size_bytes: int) -> str:
        """Formate une taille en bytes en format lisible"""
        if size_bytes < 1024:
            return f"{size_bytes} B"
        elif size_bytes < 1024 * 1024:
            return f"{size_bytes / 1024:.1f} KB"
        elif size_bytes < 1024 * 1024 * 1024:
            return f"{size_bytes / (1024 * 1024):.1f} MB"
        else:
            return f"{size_bytes / (1024 * 1024 * 1024):.2f} GB"

    def on_history_double_click(self, event):
        """Double-clic sur l'historique: ouvrir le dossier"""
        item = self.history_tree.identify_row(event.y)
        if not item:
            return

        record = db.get_download(int(item))
        if record and record.downloaded_path and os.path.isdir(record.downloaded_path):
            self._open_folder(record.downloaded_path)
        elif record and record.output_dir and os.path.isdir(record.output_dir):
            self._open_folder(record.output_dir)

    def redownload_selected(self):
        """Retélécharge les éléments sélectionnés de l'historique"""
        selected = self.history_tree.selection()
        for item in selected:
            record = db.get_download(int(item))
            if record:
                self.url_var.set(record.url)
                self.output_var.set(record.output_dir)
                self.mode_var.set(record.mode)
                self.add_download()

    def open_history_folder(self):
        """Ouvre le dossier de l'élément sélectionné"""
        selected = self.history_tree.selection()
        if selected:
            record = db.get_download(int(selected[0]))
            if record and record.downloaded_path and os.path.isdir(record.downloaded_path):
                self._open_folder(record.downloaded_path)
            elif record and record.output_dir and os.path.isdir(record.output_dir):
                self._open_folder(record.output_dir)

    def delete_from_history(self):
        """Supprime les éléments sélectionnés de l'historique"""
        selected = self.history_tree.selection()
        if not selected:
            return

        if messagebox.askyesno("Confirmation", f"Supprimer {len(selected)} élément(s) de l'historique?"):
            for item in selected:
                db.delete_record(int(item))
                self.history_tree.delete(item)
            self.update_stats()

    def clear_history(self):
        """Vide tout l'historique"""
        if messagebox.askyesno("Confirmation", "Voulez-vous vraiment vider tout l'historique?"):
            db.clear_history()
            self.load_history()

    # === Méthodes existantes ===

    def paste_url(self):
        try:
            url = self.root.clipboard_get()
            self.url_var.set(url)
        except tk.TclError:
            pass

    def browse_output(self):
        folder = filedialog.askdirectory(
            title="Choisir le dossier de téléchargement",
            initialdir=self.output_var.get()
        )
        if folder:
            self.output_var.set(folder)

    def add_download(self):
        url = self.url_var.get().strip()
        output_dir = self.output_var.get().strip()

        if not url:
            messagebox.showwarning("Attention", "Veuillez entrer une URL YouTube.")
            return

        if not output_dir:
            messagebox.showwarning("Attention", "Veuillez choisir un dossier de sortie.")
            return

        limit = None
        if self.limit_var.get().strip():
            try:
                limit = int(self.limit_var.get().strip())
            except ValueError:
                messagebox.showwarning("Attention", "La limite doit être un nombre.")
                return

        # Ajouter à la base de données
        title = url[:60] + "..." if len(url) > 60 else url
        db_id = db.add_download(url, title, output_dir, self.mode_var.get())

        # Créer la tâche
        task_id = str(uuid.uuid4())[:8]
        task = DownloadTask(
            id=task_id,
            db_id=db_id,
            url=url,
            output_dir=output_dir,
            mode=self.mode_var.get(),
            fragments=self.fragments_var.get(),
            limit=limit,
            subtitles=self.subtitles_var.get(),
            thumbnail=self.thumbnail_var.get(),
            title=title
        )

        with self.tasks_lock:
            self.tasks[task_id] = task

        self.tree.insert("", "end", iid=task_id, values=(
            task.title, task.status.value, "0%", "-", "-"
        ), tags=("pending",))

        self.url_var.set("")

        thread = threading.Thread(target=self.download_thread, args=(task_id,), daemon=True)
        thread.start()

        self.status_label.config(text=f"Tâche ajoutée: {task.title[:40]}...", foreground="blue")

    def download_thread(self, task_id: str):
        with self.tasks_lock:
            task = self.tasks.get(task_id)
            if not task:
                return

        task.status = DownloadStatus.DOWNLOADING
        db.update_progress(task.db_id, "downloading")

        Path(task.output_dir).mkdir(parents=True, exist_ok=True)

        if task.mode == "video":
            template = "%(title)s [%(id)s]/%(title)s [%(id)s].%(ext)s"
        elif task.mode == "channel":
            template = "%(channel)s/%(title)s [%(id)s]/%(title)s [%(id)s].%(ext)s"
        else:
            template = "%(playlist_title)s/%(playlist_index)s - %(title)s [%(id)s]/%(playlist_index)s - %(title)s [%(id)s].%(ext)s"

        options = {
            "format": "bestvideo[ext=mp4]+bestaudio[ext=m4a]/bestvideo+bestaudio/best",
            "merge_output_format": "mp4",
            "outtmpl": os.path.join(task.output_dir, template),
            "concurrent_fragment_downloads": task.fragments,
            "ignoreerrors": True,
            "quiet": True,
            "no_warnings": True,
            "progress_hooks": [lambda d, tid=task_id: self.progress_hook(tid, d)],
            "postprocessor_hooks": [lambda d, tid=task_id: self.postprocessor_hook(tid, d)],
            "postprocessors": [
                {"key": "FFmpegVideoConvertor", "preferedformat": "mp4"},
                {"key": "FFmpegMetadata", "add_metadata": True},
            ],
        }

        if task.subtitles:
            options["writesubtitles"] = True
            options["writeautomaticsub"] = True
            options["subtitleslangs"] = ["fr", "en"]
            options["subtitlesformat"] = "srt"

        if task.thumbnail:
            options["writethumbnail"] = True

        if task.limit and task.mode in ["channel", "playlist"]:
            options["playlistend"] = task.limit

        try:
            with yt_dlp.YoutubeDL(options) as ydl:
                info = ydl.extract_info(task.url, download=False)
                if info:
                    title = info.get("title", info.get("channel", info.get("playlist_title", "")))
                    if title:
                        task.title = title[:60] + "..." if len(title) > 60 else title
                        db.update_title(task.db_id, task.title)

                ydl.download([task.url])

            task.status = DownloadStatus.COMPLETED
            task.progress = 100.0
            task.speed = ""
            task.eta = ""

            db.update_progress(task.db_id, "completed", task.downloaded_path, task.filesize)
            self.root.after(100, self.load_history)

        except Exception as e:
            task.status = DownloadStatus.ERROR
            task.error = str(e)
            db.update_progress(task.db_id, "error", error=str(e))
            self.root.after(100, self.load_history)

    def progress_hook(self, task_id: str, d: dict):
        with self.tasks_lock:
            task = self.tasks.get(task_id)
            if not task:
                return

            if d["status"] == "downloading":
                task.status = DownloadStatus.DOWNLOADING

                downloaded = d.get("downloaded_bytes", 0)
                total = d.get("total_bytes") or d.get("total_bytes_estimate", 0)
                if total > 0:
                    task.progress = (downloaded / total) * 100
                    task.filesize = max(task.filesize, total)
                else:
                    percent_str = d.get("_percent_str", "0%").strip()
                    try:
                        task.progress = float(percent_str.replace("%", "").strip())
                    except (ValueError, AttributeError):
                        pass

                task.speed = d.get("_speed_str") or d.get("speed_str") or "-"
                task.eta = d.get("_eta_str") or d.get("eta_str") or "-"

            elif d["status"] == "finished":
                task.status = DownloadStatus.PROCESSING
                task.progress = 100.0
                task.speed = ""
                task.eta = ""
                filepath = d.get("filename", "")
                if filepath:
                    task.downloaded_path = os.path.dirname(filepath)

        # Récupérer la taille du fichier (hors du lock car I/O)
        if d["status"] == "finished":
            filepath = d.get("filename", "")
            if filepath and os.path.isfile(filepath):
                filesize = os.path.getsize(filepath)
                with self.tasks_lock:
                    task = self.tasks.get(task_id)
                    if task:
                        task.filesize = max(task.filesize, filesize)

    def postprocessor_hook(self, task_id: str, d: dict):
        with self.tasks_lock:
            task = self.tasks.get(task_id)
            if not task:
                return

            if d["status"] == "started":
                task.status = DownloadStatus.PROCESSING
            elif d["status"] == "finished":
                task.status = DownloadStatus.COMPLETED

    def refresh_display(self):
        with self.tasks_lock:
            tasks_copy = dict(self.tasks)

        downloading = 0
        completed = 0

        for task_id, task in tasks_copy.items():
            if not self.tree.exists(task_id):
                continue

            tag = task.status.name.lower()

            self.tree.item(task_id, values=(
                task.title,
                task.status.value,
                f"{task.progress:.1f}%" if task.progress > 0 else "0%",
                task.speed if task.speed else "-",
                task.eta if task.eta else "-"
            ), tags=(tag,))

            if task.status == DownloadStatus.DOWNLOADING:
                downloading += 1
            elif task.status == DownloadStatus.COMPLETED:
                completed += 1

        self.count_label.config(text=f"{downloading} en cours | {completed} terminés")
        self.root.after(200, self.refresh_display)

    def remove_selected(self):
        selected = self.tree.selection()
        for task_id in selected:
            with self.tasks_lock:
                task = self.tasks.get(task_id)
                if task and task.status == DownloadStatus.DOWNLOADING:
                    continue
                if task_id in self.tasks:
                    del self.tasks[task_id]
            if self.tree.exists(task_id):
                self.tree.delete(task_id)

    def clear_completed(self):
        with self.tasks_lock:
            to_remove = [
                tid for tid, task in self.tasks.items()
                if task.status in [DownloadStatus.COMPLETED, DownloadStatus.ERROR]
            ]
            for tid in to_remove:
                del self.tasks[tid]
                if self.tree.exists(tid):
                    self.tree.delete(tid)

    def on_double_click(self, event):
        item = self.tree.identify_row(event.y)
        if not item:
            return

        with self.tasks_lock:
            task = self.tasks.get(item)
            if not task:
                return

        folder = task.downloaded_path if task.downloaded_path else task.output_dir

        if folder and os.path.isdir(folder):
            self._open_folder(folder)
        elif task.output_dir and os.path.isdir(task.output_dir):
            self._open_folder(task.output_dir)

    def _open_folder(self, folder: str):
        if sys.platform == "darwin":
            os.system(f'open "{folder}"')
        elif sys.platform == "win32":
            os.startfile(folder)
        else:
            os.system(f'xdg-open "{folder}"')

    def open_output_folder(self):
        folder = self.output_var.get()
        if os.path.isdir(folder):
            self._open_folder(folder)


def main():
    root = tk.Tk()
    YouTubeDownloaderGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
