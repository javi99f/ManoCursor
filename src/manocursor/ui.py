from __future__ import annotations

import queue
import threading
import webbrowser
from pathlib import Path
from tkinter import BooleanVar, DoubleVar, IntVar, StringVar, Tk, messagebox
from tkinter import ttk

from PIL import Image, ImageTk

from . import __version__
from .config import AppConfig, REPOSITORY_URL, load_config, save_config
from .geometry import ActiveRegion, Point
from .session import ControlSession, SessionUpdate
from .tracking import resource_path
from .updater import UpdateInfo, check_for_updates


BACKGROUND = "#09111f"
PANEL = "#111c2e"
PANEL_LIGHT = "#17243a"
TEXT = "#eef4fb"
MUTED = "#9aa9bc"
ACCENT = "#2dd4bf"
DANGER = "#fb7185"


class ManoCursorApp:
    def __init__(self) -> None:
        self.config = load_config()
        self.root = Tk()
        self.root.title(f"ManoCursor {__version__}")
        self.root.geometry("1080x700")
        self.root.minsize(920, 620)
        self.root.configure(bg=BACKGROUND)
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.bind("<space>", self._space_pressed)

        icon_path = resource_path("assets/icon.ico")
        if icon_path.exists():
            try:
                self.root.iconbitmap(str(icon_path))
            except Exception:
                pass

        self.session: ControlSession | None = None
        self.preview_photo: ImageTk.PhotoImage | None = None
        self._error_shown = False
        self._calibration_step = 0
        self._calibration_first: Point | None = None
        self._latest_release: UpdateInfo | None = None

        self.camera_var = IntVar(value=self.config.camera_index)
        self.mirror_var = BooleanVar(value=self.config.mirror)
        self.smoothing_var = DoubleVar(value=self.config.smoothing)
        self.pinch_sensitivity_var = DoubleVar(value=self.config.pinch_sensitivity)
        self.update_var = BooleanVar(value=self.config.check_updates)
        self.status_var = StringVar(value="Preparado · el control empieza pausado")
        self.camera_status_var = StringVar(value="Sin cámara")
        self.update_status_var = StringVar(value="Actualizaciones: sin comprobar")

        self._configure_styles()
        self._build_layout()
        self.root.after(16, self._poll_session)
        if self.config.check_updates:
            self.root.after(700, self.check_updates)

    def _configure_styles(self) -> None:
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure("Root.TFrame", background=BACKGROUND)
        style.configure("Panel.TFrame", background=PANEL)
        style.configure("Card.TFrame", background=PANEL_LIGHT)
        style.configure("Title.TLabel", background=BACKGROUND, foreground=TEXT, font=("Segoe UI", 25, "bold"))
        style.configure("Subtitle.TLabel", background=BACKGROUND, foreground=MUTED, font=("Segoe UI", 10))
        style.configure("Panel.TLabel", background=PANEL, foreground=TEXT, font=("Segoe UI", 10))
        style.configure("Muted.TLabel", background=PANEL, foreground=MUTED, font=("Segoe UI", 9))
        style.configure("Status.TLabel", background=PANEL_LIGHT, foreground=TEXT, font=("Segoe UI", 11, "bold"))
        style.configure("Accent.TButton", background=ACCENT, foreground="#05211d", font=("Segoe UI", 10, "bold"), padding=10)
        style.map("Accent.TButton", background=[("active", "#5eead4"), ("disabled", "#405265")])
        style.configure("Secondary.TButton", background="#25344b", foreground=TEXT, font=("Segoe UI", 9, "bold"), padding=9)
        style.map("Secondary.TButton", background=[("active", "#334866"), ("disabled", "#1b2738")])
        style.configure("TCheckbutton", background=PANEL, foreground=TEXT, font=("Segoe UI", 9))
        style.map("TCheckbutton", background=[("active", PANEL)])
        style.configure("Root.TCheckbutton", background=BACKGROUND, foreground=MUTED, font=("Segoe UI", 9))
        style.map("Root.TCheckbutton", background=[("active", BACKGROUND)])
        style.configure("TCombobox", fieldbackground="#24344c", background="#24344c", foreground=TEXT, padding=7)
        style.configure("Horizontal.TScale", background=PANEL, troughcolor="#25344b")

    def _build_layout(self) -> None:
        root_frame = ttk.Frame(self.root, style="Root.TFrame", padding=(24, 14, 24, 14))
        root_frame.pack(fill="both", expand=True)

        header = ttk.Frame(root_frame, style="Root.TFrame")
        header.pack(fill="x", pady=(0, 12))
        ttk.Label(header, text="ManoCursor", style="Title.TLabel").pack(side="left")
        ttk.Label(
            header,
            text=f"v{__version__}  ·  El ratón que controlas con la mano",
            style="Subtitle.TLabel",
        ).pack(side="left", padx=(15, 0), pady=(13, 0))
        self.update_button = ttk.Button(
            header,
            text="Buscar actualizaciones",
            style="Secondary.TButton",
            command=self.check_updates,
        )
        self.update_button.pack(side="right", pady=(5, 0))
        ttk.Checkbutton(
            header,
            text="Al iniciar",
            variable=self.update_var,
            command=self._save_preferences,
            style="Root.TCheckbutton",
        ).pack(side="right", padx=(0, 10), pady=(10, 0))

        body = ttk.Frame(root_frame, style="Root.TFrame")
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=0, minsize=310)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)

        controls = ttk.Frame(body, style="Panel.TFrame", padding=(20, 14))
        controls.grid(row=0, column=0, sticky="nsew", padx=(0, 18))
        preview_card = ttk.Frame(body, style="Panel.TFrame", padding=14)
        preview_card.grid(row=0, column=1, sticky="nsew")

        ttk.Label(controls, text="Cámara", style="Panel.TLabel", font=("Segoe UI", 12, "bold")).pack(anchor="w")
        ttk.Label(
            controls,
            text="Elige Camo · ManoCursor solicita 720p a 60 FPS",
            style="Muted.TLabel",
            wraplength=260,
        ).pack(anchor="w", pady=(3, 8))
        self.camera_combo = ttk.Combobox(
            controls,
            textvariable=self.camera_var,
            values=tuple(range(0, 7)),
            state="readonly",
            width=12,
        )
        self.camera_combo.pack(fill="x")

        ttk.Checkbutton(controls, text="Vista en espejo", variable=self.mirror_var).pack(anchor="w", pady=(10, 2))
        ttk.Label(controls, text="Cursor · estabilidad ↔ rapidez", style="Panel.TLabel").pack(anchor="w", pady=(10, 2))
        self.smoothing_scale = ttk.Scale(controls, from_=0.12, to=0.72, variable=self.smoothing_var, orient="horizontal")
        self.smoothing_scale.pack(fill="x")

        ttk.Label(controls, text="Pinza · precisa ↔ más fácil", style="Panel.TLabel").pack(anchor="w", pady=(10, 2))
        self.pinch_sensitivity_scale = ttk.Scale(
            controls,
            from_=0.30,
            to=0.52,
            variable=self.pinch_sensitivity_var,
            orient="horizontal",
        )
        self.pinch_sensitivity_scale.pack(fill="x", pady=(0, 12))

        self.start_button = ttk.Button(controls, text="Iniciar cámara", style="Accent.TButton", command=self.toggle_session)
        self.start_button.pack(fill="x", pady=(0, 8))
        self.pause_button = ttk.Button(controls, text="Reanudar control · F8", style="Secondary.TButton", command=self.toggle_pause, state="disabled")
        self.pause_button.pack(fill="x", pady=(0, 8))
        self.calibrate_button = ttk.Button(controls, text="Calibrar área", style="Secondary.TButton", command=self.calibrate, state="disabled")
        self.calibrate_button.pack(fill="x")

        separator = ttk.Separator(controls, orient="horizontal")
        separator.pack(fill="x", pady=11)
        ttk.Label(controls, text="Gestos", style="Panel.TLabel", font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(0, 6))
        for text in (
            "Índice · mover",
            "Pinza breve · clic izquierdo",
            "Dos pinzas · doble clic",
            "Pinza quieta · clic derecho",
            "Pinza en movimiento · arrastrar",
        ):
            ttk.Label(controls, text=f"•  {text}", style="Muted.TLabel").pack(anchor="w", pady=1)

        status_card = ttk.Frame(preview_card, style="Card.TFrame", padding=(14, 11))
        status_card.pack(fill="x", pady=(0, 12))
        ttk.Label(status_card, textvariable=self.status_var, style="Status.TLabel").pack(side="left")
        ttk.Label(status_card, textvariable=self.camera_status_var, style="Status.TLabel", foreground=ACCENT).pack(side="right")

        self.preview_label = ttk.Label(
            preview_card,
            text="La imagen de Camo aparecerá aquí\n\nEl control comienza siempre en pausa",
            anchor="center",
            justify="center",
            background="#050a12",
            foreground=MUTED,
            font=("Segoe UI", 13),
        )
        self.preview_label.pack(fill="both", expand=True)

        footer = ttk.Frame(root_frame, style="Root.TFrame")
        footer.pack(fill="x", pady=(8, 0))
        ttk.Label(footer, text="Privado por diseño · la cámara se procesa solo en este ordenador", style="Subtitle.TLabel").pack(side="left")
        repo = ttk.Label(footer, text="GitHub · actualizaciones", style="Subtitle.TLabel", cursor="hand2")
        repo.pack(side="right")
        repo.bind("<Button-1>", lambda _event: webbrowser.open(REPOSITORY_URL))

    def toggle_session(self) -> None:
        if self.session and self.session.running:
            self._stop_session()
            return
        self._save_preferences()
        self._error_shown = False
        self.session = ControlSession(self.config)
        self.session.start()
        self.camera_combo.configure(state="disabled")
        self.start_button.configure(text="Detener cámara")
        self.pause_button.configure(state="normal", text="Reanudar control · F8")
        self.calibrate_button.configure(state="normal")
        self.status_var.set("Abriendo la cámara…")

    def _stop_session(self) -> None:
        if self.session:
            self.session.stop()
        self._calibration_step = 0
        self._calibration_first = None
        self.camera_combo.configure(state="readonly")
        self.start_button.configure(text="Iniciar cámara")
        self.pause_button.configure(state="disabled", text="Reanudar control · F8")
        self.calibrate_button.configure(state="disabled", text="Calibrar área")
        self.status_var.set("Cámara detenida")
        self.camera_status_var.set("Sin cámara")

    def toggle_pause(self) -> None:
        if self.session and self.session.running:
            self.session.request_toggle_pause()

    def calibrate(self) -> None:
        if not self.session or not self.session.running:
            messagebox.showinfo("Calibración", "Inicia primero la cámara.", parent=self.root)
            return
        if self._calibration_step == 0:
            self.session.request_pause(True)
            self._calibration_step = 1
            self._calibration_first = None
            self.calibrate_button.configure(text="Capturar esquina superior izquierda")
            self.status_var.set("Coloca el índice arriba a la izquierda y pulsa Espacio")
            return
        self._capture_calibration_point()

    def _space_pressed(self, _event=None) -> None:
        if self._calibration_step:
            self._capture_calibration_point()

    def _capture_calibration_point(self) -> None:
        if not self.session:
            return
        point = self.session.latest_hand_point()
        if point is None:
            messagebox.showwarning("Calibración", "No veo la mano. Muestra el índice e inténtalo otra vez.", parent=self.root)
            return
        if self._calibration_step == 1:
            self._calibration_first = point
            self._calibration_step = 2
            self.calibrate_button.configure(text="Capturar esquina inferior derecha")
            self.status_var.set("Coloca el índice abajo a la derecha y pulsa Espacio")
            return

        first = self._calibration_first
        if first is None:
            self._calibration_step = 0
            return
        region = ActiveRegion(
            min(first.x, point.x),
            min(first.y, point.y),
            max(first.x, point.x),
            max(first.y, point.y),
        )
        if not region.is_valid(0.18):
            messagebox.showwarning(
                "Calibración",
                "Los dos puntos están demasiado cerca. Sepáralos más y repite.",
                parent=self.root,
            )
            self._calibration_step = 0
            self.calibrate_button.configure(text="Calibrar área")
            return

        self.config.region_x_min = region.x_min
        self.config.region_y_min = region.y_min
        self.config.region_x_max = region.x_max
        self.config.region_y_max = region.y_max
        save_config(self.config)
        self.session.set_region(region)
        self._calibration_step = 0
        self._calibration_first = None
        self.calibrate_button.configure(text="Calibrar área")
        self.status_var.set("Calibración guardada · pulsa F8 para empezar")

    def _save_preferences(self) -> None:
        self.config.camera_index = int(self.camera_var.get())
        self.config.mirror = bool(self.mirror_var.get())
        self.config.smoothing = float(self.smoothing_var.get())
        self.config.pinch_sensitivity = float(self.pinch_sensitivity_var.get())
        self.config.check_updates = bool(self.update_var.get())
        save_config(self.config)

    def _poll_session(self) -> None:
        if self.session:
            latest: SessionUpdate | None = None
            while True:
                try:
                    latest = self.session.updates.get_nowait()
                except queue.Empty:
                    break
            if latest:
                self._apply_update(latest)
        self.root.after(16, self._poll_session)

    def _apply_update(self, update: SessionUpdate) -> None:
        if update.error:
            if not self._error_shown:
                self._error_shown = True
                messagebox.showerror("ManoCursor", update.error, parent=self.root)
                self._stop_session()
            return
        if self._calibration_step == 0:
            self.status_var.set(update.status)
        self.camera_status_var.set("Mano detectada" if update.hand_visible else "Buscando mano")
        self.pause_button.configure(
            text="Reanudar control · F8" if update.paused else "Pausar control · F8"
        )
        if update.frame_rgb is not None:
            image = Image.fromarray(update.frame_rgb)
            image.thumbnail((720, 510), Image.Resampling.BILINEAR)
            if (
                self.preview_photo is None
                or self.preview_photo.width() != image.width
                or self.preview_photo.height() != image.height
            ):
                self.preview_photo = ImageTk.PhotoImage(image=image)
                self.preview_label.configure(image=self.preview_photo, text="")
            else:
                self.preview_photo.paste(image)

    def check_updates(self) -> None:
        self.update_button.configure(state="disabled")
        self.update_status_var.set("Buscando la última versión…")

        def worker() -> None:
            try:
                info = check_for_updates(__version__)
                self.root.after(0, lambda: self._show_update_result(info, None))
            except Exception as error:
                self.root.after(0, lambda: self._show_update_result(None, str(error)))

        threading.Thread(target=worker, name="ManoCursorUpdater", daemon=True).start()

    def _show_update_result(self, info: UpdateInfo | None, error: str | None) -> None:
        self.update_button.configure(state="normal")
        if error:
            self.update_status_var.set("Aún no hay una release publicada o no hay conexión")
            self.update_button.configure(text="Buscar actualizaciones")
            return
        if not info:
            return
        self._latest_release = info
        if info.available:
            self.update_status_var.set(f"Nueva versión {info.latest_version} disponible")
            self.update_button.configure(text=f"Descargar {info.latest_version}")
            if messagebox.askyesno(
                "Actualización disponible",
                f"Está disponible ManoCursor {info.latest_version}. ¿Quieres abrir la descarga?",
                parent=self.root,
            ):
                webbrowser.open(info.release_url)
        else:
            self.update_status_var.set(f"ManoCursor {info.current_version} está al día")
            self.update_button.configure(text="Buscar actualizaciones")

    def close(self) -> None:
        self._save_preferences()
        if self.session:
            self.session.stop()
        self.root.destroy()

    def run(self) -> None:
        self.root.mainloop()


def run_app() -> None:
    ManoCursorApp().run()
