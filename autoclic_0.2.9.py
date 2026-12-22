import ctypes
import json
import math
import os
import sys
import tkinter as tk
from tkinter import ttk, messagebox
import threading
import time
from pynput.mouse import Button, Controller
from pynput import keyboard

# ============================================================
#  CONFIGURACIÓN DPI PARA WINDOWS
# ============================================================
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
HWND_TOPMOST = -1
SWP_NOMOVE = 0x0002
SWP_NOSIZE = 0x0001
SWP_NOACTIVATE = 0x0010


# ============================================================
#  RUTAS PARA DESARROLLO Y EJECUTABLE (.exe)
# ============================================================
def resource_path(relative_path):
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)


if getattr(sys, "frozen", False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.abspath(".")

CONFIG_FILE = os.path.join(BASE_DIR, "autoclick_config.txt")
QR_FILE = "cafe.png"


# ============================================================
#  UTILIDADES DE TIEMPO
# ============================================================
def parse_interval(m_str, s_str):
    try:
        m = int(m_str or 0)
        s = float(s_str or 0)
        total = m * 60 + s
        return total if total > 0.05 else 0.1
    except ValueError:
        return 0.1


def format_interval(seconds):
    m = int(seconds // 60)
    s = seconds - m * 60
    if m > 0:
        return f"{m}m {int(s) if s == int(s) else s:g}s"
    return f"{int(s) if s == int(s) else s:g}s"


# ============================================================
#  MODELO DE OBJETIVO DE CLIC
# ============================================================
class ClickTarget:
    def __init__(self, x, y, radius=10, interval=0.1):
        self.x = x
        self.y = y
        self.radius = radius
        self.interval = interval


# ============================================================
#  VENTANA FLOTANTE DEL CÍRCULO
# ============================================================
class TargetOverlay(tk.Toplevel):
    def __init__(self, master, target: ClickTarget, number: int, on_move, on_delete):
        super().__init__(master)
        self.target = target
        self.number = number
        self.on_move = on_move
        self.on_delete = on_delete

        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.attributes("-transparentcolor", "black")
        self.config(bg="black")

        self.canvas = tk.Canvas(self, bg="black", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)

        self._click_through = False
        self._drag_offset = (0, 0)

        self._draw()
        self._update_geometry()
        self._force_topmost()

        self.canvas.bind("<ButtonPress-1>", self._start_drag)
        self.canvas.bind("<B1-Motion>", self._drag)
        self.canvas.bind("<Double-Button-1>", lambda e: self.on_delete(self))

    def _get_hwnd(self):
        self.update_idletasks()
        return ctypes.windll.user32.GetParent(self.winfo_id())

    def _force_topmost(self):
        try:
            hwnd = self._get_hwnd()
            ctypes.windll.user32.SetWindowPos(
                hwnd, HWND_TOPMOST, 0, 0, 0, 0,
                SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE
            )
        except Exception:
            pass

    def set_click_through(self, enable: bool):
        self._click_through = enable
        try:
            hwnd = self._get_hwnd()
            ex_style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            if enable:
                ex_style |= WS_EX_LAYERED | WS_EX_TRANSPARENT
            else:
                ex_style &= ~WS_EX_TRANSPARENT
            ctypes.windll.user32.SetWindowLongW(hwnd, GWL_EXSTYLE, ex_style)
        except Exception:
            pass

    def set_number(self, number: int):
        if self.number != number:
            self.number = number
            self._draw()

    def _draw(self):
        self.canvas.delete("all")
        d = self.target.radius * 2
        self.canvas.create_oval(
            1, 1, d - 1, d - 1,
            fill="#1E90FF",
            outline="#00BFFF",
            width=2,
            stipple="gray50",
        )
        font_size = max(8, int(d * 0.4))
        self.canvas.create_text(
            d / 2, d / 2,
            text=str(self.number),
            fill="white",
            font=("Segoe UI", font_size, "bold"),
        )

    def _update_geometry(self):
        d = self.target.radius * 2
        self.geometry(f"{d}x{d}+{self.target.x}+{self.target.y}")

    def _start_drag(self, event):
        if self._click_through:
            return
        self._drag_offset = (event.x, event.y)

    def _drag(self, event):
        if self._click_through:
            return
        new_x = event.x_root - self._drag_offset[0]
        new_y = event.y_root - self._drag_offset[1]
        self.target.x = new_x
        self.target.y = new_y
        self.geometry(f"+{new_x}+{new_y}")
        self.on_move(self.target)

    def refresh(self):
        self._draw()
        self._update_geometry()
        self._force_topmost()


# ============================================================
#  BARRA FLOTANTE DE 3 BOTONES (PLAY/STOP, CONFIG, MOVER)
# ============================================================
class FloatingControlBar:
    BG_TRANSPARENT = "#010203"
    BG_BAR = "#333333"
    COLOR_PLAY = "#1E90FF"
    COLOR_STOP = "#E53935"
    COLOR_GEAR = "#607D8B"
    COLOR_MOVE = "#F0F0F0"

    def __init__(self, app, master):
        self.app = app
        self.bar = tk.Toplevel(master)
        self.bar.overrideredirect(True)
        self.bar.attributes("-topmost", True)
        self.bar.attributes("-transparentcolor", self.BG_TRANSPARENT)
        self.bar.config(bg=self.BG_TRANSPARENT)

        self.w, self.h = 46, 150
        self.canvas = tk.Canvas(
            self.bar, width=self.w, height=self.h,
            bg=self.BG_TRANSPARENT, highlightthickness=0
        )
        self.canvas.pack()

        self.is_running = False
        self._dragging = False
        self._drag_dx = 0
        self._drag_dy = 0

        self.draw_bar()

        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_motion)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.canvas.bind("<Motion>", self._on_hover)
        self.canvas.bind("<Button-3>", self._show_context_menu)

    def draw_bar(self):
        c = self.canvas
        c.delete("all")

        # Fondo gris oscuro redondeado
        pts = [
            (6, 2), (40, 2), (44, 6), (44, 144),
            (40, 148), (6, 148), (2, 144), (2, 6)
        ]
        c.create_polygon(pts, fill=self.BG_BAR, outline=self.BG_BAR, smooth=True)

        # 1. Botón Play / Stop (centro y=26)
        if not self.is_running:
            # Triángulo azul redondeado
            c.create_polygon(
                15, 14, 35, 27, 15, 40,
                fill=self.COLOR_PLAY, outline=self.COLOR_PLAY,
                width=4, joinstyle=tk.ROUND
            )
        else:
            # Cuadrado rojo redondeado
            c.create_polygon(
                14, 18, 32, 18, 32, 36, 14, 36,
                fill=self.COLOR_STOP, outline=self.COLOR_STOP,
                width=4, joinstyle=tk.ROUND
            )

        # 2. Rueda dentada (centro y=73)
        self._draw_gear(c, 23, 73, r_out=12, r_root=8.5, r_hole=4.2)

        # 3. Flechas 4 direcciones (centro y=120)
        col = self.COLOR_MOVE
        c.create_line(23, 107, 23, 133, fill=col, width=3)
        c.create_line(10, 120, 36, 120, fill=col, width=3)
        c.create_polygon(23, 103, 18, 110, 28, 110, fill=col)
        c.create_polygon(23, 137, 18, 130, 28, 130, fill=col)
        c.create_polygon(7, 120, 14, 115, 14, 125, fill=col)
        c.create_polygon(39, 120, 32, 115, 32, 125, fill=col)

    def _draw_gear(self, c, cx, cy, r_out, r_root, r_hole):
        pts = []
        teeth = 8
        step = 360.0 / teeth
        for i in range(teeth):
            base = i * step
            a1 = math.radians(base - 11)
            a2 = math.radians(base - 7)
            a3 = math.radians(base + 7)
            a4 = math.radians(base + 11)
            pts.extend([
                (cx + r_root * math.cos(a1), cy + r_root * math.sin(a1)),
                (cx + r_out * math.cos(a2), cy + r_out * math.sin(a2)),
                (cx + r_out * math.cos(a3), cy + r_out * math.sin(a3)),
                (cx + r_root * math.cos(a4), cy + r_root * math.sin(a4)),
            ])
        c.create_polygon(pts, fill=self.COLOR_GEAR, outline=self.COLOR_GEAR)
        c.create_oval(
            cx - r_hole, cy - r_hole, cx + r_hole, cy + r_hole,
            fill=self.BG_BAR, outline=self.BG_BAR
        )

    def update_play_state(self, running: bool):
        self.is_running = running
        self.draw_bar()

    # ------------------ Eventos del Canvas ------------------
    def _on_hover(self, event):
        if event.y < 50 or event.y < 96:
            self.canvas.config(cursor="hand2")
        else:
            self.canvas.config(cursor="fleur")

    def _on_press(self, event):
        if event.y < 50:
            # Play / Stop
            if self.app.running:
                self.app.stop_clicking()
            else:
                self.app.start_clicking()
        elif event.y < 96:
            # Engranaje: mostrar / ocultar configuración
            self.app.toggle_config()
        else:
            # Zona de arrastre (flechas)
            self._dragging = True
            self._drag_dx = event.x_root - self.bar.winfo_x()
            self._drag_dy = event.y_root - self.bar.winfo_y()

    def _on_motion(self, event):
        if not self._dragging:
            return
        sw = self.bar.winfo_screenwidth()
        sh = self.bar.winfo_screenheight()
        nx = event.x_root - self._drag_dx
        ny = event.y_root - self._drag_dy
        nx = max(0, min(nx, sw - self.w))
        ny = max(0, min(ny, sh - self.h))
        self.bar.geometry(f"+{nx}+{ny}")

    def _on_release(self, event):
        self._dragging = False

    def _show_context_menu(self, event):
        menu = tk.Menu(self.bar, tearoff=0)
        menu.add_command(label="Mostrar / Ocultar Configuración", command=self.app.toggle_config)
        menu.add_separator()
        menu.add_command(label="Salir", command=self.app.exit_app)
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()


# ============================================================
#  APLICACIÓN PRINCIPAL
# ============================================================
class AutoClickerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Auto Clicker")
        self.root.geometry("280x390")
        self.root.resizable(False, False)

        self.mouse = Controller()
        self.running = False
        self.click_thread = None
        self.listener = None
        self.hotkey = keyboard.Key.f7
        self.hotkey_name = "F7"
        self.hotkey_listening = False
        self._loading_target = False
        self._config_centered = False

        self.mins_var = tk.StringVar(value="0")
        self.secs_var = tk.StringVar(value="1")
        self.repeat_mode_var = tk.IntVar(value=2)
        self.repeat_times_var = tk.StringVar(value="1")
        self.diameter_var = tk.IntVar(value=20)

        self.targets = []
        self.overlays = []

        self.build_ui()
        self.start_keyboard_listener()
        self._keep_overlays_topmost()

        self.mins_var.trace_add("write", self._on_top_interval_edited)
        self.secs_var.trace_add("write", self._on_top_interval_edited)

        # Ocultar ventana de configuración al inicio y mostrar solo barra flotante
        self.root.protocol("WM_DELETE_WINDOW", self.root.withdraw)
        self.root.withdraw()
        self.floating_bar = FloatingControlBar(self, self.root)

        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        self.floating_bar.bar.geometry(f"46x150+{sw - 70}+{sh // 2 - 75}")

    # --------------------------------------------------------
    #  MOSTRAR / OCULTAR CONFIGURACIÓN
    # --------------------------------------------------------
    def toggle_config(self):
        if self.root.state() == "withdrawn" or not self.root.winfo_viewable():
            if not self._config_centered:
                w, h = 280, 390
                sw = self.root.winfo_screenwidth()
                sh = self.root.winfo_screenheight()
                x = (sw - w) // 2
                y = (sh - h) // 2
                self.root.geometry(f"{w}x{h}+{x}+{y}")
                self._config_centered = True
            self.root.deiconify()
            self.root.lift()
            self.root.focus_force()
        else:
            self.root.withdraw()

    def exit_app(self):
        if self.running:
            self.stop_clicking()
        for ov in list(self.overlays):
            try:
                ov.destroy()
            except Exception:
                pass
        try:
            self.floating_bar.bar.destroy()
        except Exception:
            pass
        self.root.destroy()

    # --------------------------------------------------------
    #  INTERFAZ COMPACTA (CONFIGURACIÓN)
    # --------------------------------------------------------
    def build_ui(self):
        f_interval = ttk.LabelFrame(self.root, text="Intervalo de clic (Nuevo / Seleccionado)")
        f_interval.place(x=10, y=5, width=260, height=45)
        ttk.Label(f_interval, text="Min:").place(x=10, y=8)
        ttk.Entry(f_interval, textvariable=self.mins_var, width=4).place(x=45, y=6)
        ttk.Label(f_interval, text="Seg:").place(x=100, y=8)
        ttk.Entry(f_interval, textvariable=self.secs_var, width=4).place(x=135, y=6)

        f_repeat = ttk.LabelFrame(self.root, text="Repeticiones de clic")
        f_repeat.place(x=10, y=55, width=260, height=65)
        ttk.Radiobutton(f_repeat, text="Repetir", variable=self.repeat_mode_var, value=1).place(x=8, y=6)
        ttk.Spinbox(f_repeat, from_=1, to=999999, textvariable=self.repeat_times_var, width=5).place(x=75, y=6)
        ttk.Label(f_repeat, text="veces").place(x=125, y=8)
        ttk.Radiobutton(f_repeat, text="Repetir hasta detener", variable=self.repeat_mode_var, value=2).place(x=8, y=32)

        f_targets = ttk.LabelFrame(self.root, text="Posición del cursor (Multiclic)")
        f_targets.place(x=10, y=125, width=260, height=155)
        ttk.Label(f_targets, text="Diám:").place(x=6, y=8)
        ttk.Radiobutton(f_targets, text="20px", variable=self.diameter_var, value=20, command=self._on_diameter_change).place(x=45, y=6)
        ttk.Radiobutton(f_targets, text="25px", variable=self.diameter_var, value=25, command=self._on_diameter_change).place(x=100, y=6)
        ttk.Radiobutton(f_targets, text="30px", variable=self.diameter_var, value=30, command=self._on_diameter_change).place(x=155, y=6)
        ttk.Button(f_targets, text="Agregar clic", command=self.add_target_at_center).place(x=6, y=32, width=120, height=24)
        ttk.Button(f_targets, text="Borrar todos", command=self.clear_targets).place(x=132, y=32, width=120, height=24)
        ttk.Label(f_targets, text="Objetivos activos (selecciona para editar Min/Seg):").place(x=6, y=60)

        self.listbox_targets = tk.Listbox(f_targets, height=2, width=22, font=("Segoe UI", 8), exportselection=False)
        self.listbox_targets.place(x=6, y=78, width=168, height=36)
        self.listbox_targets.bind("<<ListboxSelect>>", self._on_listbox_select)

        scroll = ttk.Scrollbar(f_targets, orient="vertical", command=self.listbox_targets.yview)
        scroll.place(x=175, y=78, width=12, height=36)
        self.listbox_targets.config(yscrollcommand=scroll.set)

        ttk.Button(f_targets, text="Eliminar", command=self.delete_selected_target).place(x=192, y=78, width=58, height=36)
        ttk.Label(f_targets, text="Arrastra círculos. Doble clic en círculo borra.", foreground="gray", font=("Segoe UI", 7)).place(x=6, y=120)

        self.btn_start = ttk.Button(self.root, text="▶ Play", command=self.start_clicking)
        self.btn_start.place(x=10, y=284, width=72, height=26)
        self.btn_stop = ttk.Button(self.root, text="■ Stop", command=self.stop_clicking, state="disabled")
        self.btn_stop.place(x=85, y=284, width=72, height=26)
        self.btn_hotkey = ttk.Button(self.root, text=f"Tecla: {self.hotkey_name}", command=self.start_hotkey_listen)
        self.btn_hotkey.place(x=160, y=284, width=110, height=26)

        ttk.Button(self.root, text="Salvar config.", command=self.save_configuration).place(x=10, y=314, width=125, height=24)
        ttk.Button(self.root, text="Restaurar config.", command=self.restore_configuration).place(x=145, y=314, width=125, height=24)

        self.status_lbl = ttk.Label(self.root, text="Detenido", foreground="gray", font=("Segoe UI", 8))
        self.status_lbl.place(x=10, y=347)
        ttk.Button(self.root, text="Ayuda", command=self.show_help).place(x=95, y=342, width=68, height=24)
        ttk.Button(self.root, text="Donar un Café", command=self.show_donate_qr).place(x=167, y=342, width=103, height=24)

    # --------------------------------------------------------
    #  SINCRONIZACIÓN DE TIEMPO
    # --------------------------------------------------------
    def _on_listbox_select(self, event=None):
        sel = self.listbox_targets.curselection()
        if not sel:
            return
        idx = sel[0]
        if idx >= len(self.targets):
            return
        target = self.targets[idx]
        m = int(target.interval // 60)
        s = target.interval - m * 60
        s_str = str(int(s)) if s == int(s) else f"{s:g}"
        self._loading_target = True
        self.mins_var.set(str(m))
        self.secs_var.set(s_str)
        self._loading_target = False

    def _on_top_interval_edited(self, *args):
        if self._loading_target or self.running:
            return
        sel = self.listbox_targets.curselection()
        if not sel:
            return
        idx = sel[0]
        if idx < len(self.targets):
            self.targets[idx].interval = parse_interval(self.mins_var.get(), self.secs_var.get())
            self._refresh_target_list(keep_selection=idx)

    # --------------------------------------------------------
    #  MANTENER CÍRCULOS SIEMPRE ENCIMA
    # --------------------------------------------------------
    def _keep_overlays_topmost(self):
        for ov in self.overlays:
            if ov.winfo_exists():
                ov._force_topmost()
        self.root.after(500, self._keep_overlays_topmost)

    # --------------------------------------------------------
    #  OBJETIVOS Y OVERLAYS
    # --------------------------------------------------------
    def _on_diameter_change(self):
        diameter = self.diameter_var.get()
        for target, overlay in zip(self.targets, self.overlays):
            target.radius = diameter // 2
            overlay.refresh()
        sel = self.listbox_targets.curselection()
        keep = sel[0] if sel else None
        self._refresh_target_list(keep_selection=keep)

    def add_target_at_center(self):
        secs = parse_interval(self.mins_var.get(), self.secs_var.get())
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        target = ClickTarget(sw // 2, sh // 2, radius=self.diameter_var.get() // 2, interval=secs)
        self.targets.append(target)
        number = len(self.targets)
        overlay = TargetOverlay(self.root, target, number, self._on_target_moved, self._on_target_deleted_from_overlay)
        self.overlays.append(overlay)
        new_idx = len(self.targets) - 1
        self._refresh_target_list(keep_selection=new_idx)

    def _on_target_moved(self, target):
        sel = self.listbox_targets.curselection()
        keep = sel[0] if sel else None
        self._refresh_target_list(keep_selection=keep)

    def _on_target_deleted_from_overlay(self, overlay):
        idx = self.overlays.index(overlay)
        overlay.destroy()
        self.overlays.pop(idx)
        self.targets.pop(idx)
        self._refresh_target_list()

    def _refresh_target_list(self, keep_selection=None):
        for i, ov in enumerate(self.overlays):
            if ov.winfo_exists():
                ov.set_number(i + 1)
        self.listbox_targets.delete(0, tk.END)
        for i, t in enumerate(self.targets):
            self.listbox_targets.insert(
                tk.END,
                f"#{i+1} {int(t.x)},{int(t.y)} Ø{t.radius*2} {format_interval(t.interval)}"
            )
        if keep_selection is not None and keep_selection < len(self.targets):
            self.listbox_targets.selection_set(keep_selection)

    def delete_selected_target(self):
        sel = self.listbox_targets.curselection()
        if not sel:
            return
        idx = sel[0]
        self.overlays[idx].destroy()
        self.overlays.pop(idx)
        self.targets.pop(idx)
        self._refresh_target_list()

    def clear_targets(self):
        for ov in self.overlays:
            ov.destroy()
        self.overlays.clear()
        self.targets.clear()
        self._refresh_target_list()

    # --------------------------------------------------------
    #  GUARDAR / RESTAURAR CONFIGURACIÓN
    # --------------------------------------------------------
    def save_configuration(self):
        data = {
            "mins": self.mins_var.get(),
            "secs": self.secs_var.get(),
            "repeat_mode": self.repeat_mode_var.get(),
            "repeat_times": self.repeat_times_var.get(),
            "diameter": self.diameter_var.get(),
            "targets": [
                {"x": t.x, "y": t.y, "radius": t.radius, "interval": t.interval}
                for t in self.targets
            ],
        }
        try:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            self.status_lbl.config(text="Configuración salvada", foreground="blue")
        except Exception as e:
            messagebox.showerror("Error al salvar", f"No se pudo guardar la configuración:\n{e}")

    def restore_configuration(self):
        if not os.path.exists(CONFIG_FILE):
            messagebox.showwarning("Restaurar", f"No se encontró el archivo {CONFIG_FILE}.")
            return
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception as e:
            messagebox.showerror("Error al restaurar", f"Archivo de configuración inválido:\n{e}")
            return

        if self.running:
            self.stop_clicking()
        self.clear_targets()

        self._loading_target = True
        self.mins_var.set(str(data.get("mins", "0")))
        self.secs_var.set(str(data.get("secs", "1")))
        self.repeat_mode_var.set(int(data.get("repeat_mode", 2)))
        self.repeat_times_var.set(str(data.get("repeat_times", "1")))
        self.diameter_var.set(int(data.get("diameter", 20)))
        self._loading_target = False

        for item in data.get("targets", []):
            t = ClickTarget(
                x=float(item.get("x", 0)),
                y=float(item.get("y", 0)),
                radius=int(item.get("radius", 10)),
                interval=float(item.get("interval", 1.0)),
            )
            self.targets.append(t)
            ov = TargetOverlay(
                self.root, t, len(self.targets),
                self._on_target_moved, self._on_target_deleted_from_overlay
            )
            self.overlays.append(ov)

        self._refresh_target_list()
        self.status_lbl.config(text="Configuración restaurada", foreground="blue")

    # --------------------------------------------------------
    #  CLICS SOBRE OTRAS APLICACIONES
    # --------------------------------------------------------
    def start_clicking(self):
        if self.running:
            return
        if not self.targets:
            self.add_target_at_center()
        self.running = True
        for ov in self.overlays:
            ov.set_click_through(True)
        self.btn_start.config(state="disabled")
        self.btn_stop.config(state="normal")
        self.status_lbl.config(text="Ejecutando...", foreground="green")
        self.floating_bar.update_play_state(True)
        self.click_thread = threading.Thread(target=self.click_loop, daemon=True)
        self.click_thread.start()

    def stop_clicking(self):
        if not self.running:
            return
        self.running = False
        for ov in self.overlays:
            ov.set_click_through(False)
        self.btn_start.config(state="normal")
        self.btn_stop.config(state="disabled")
        self.status_lbl.config(text="Detenido", foreground="gray")
        self.floating_bar.update_play_state(False)

    def click_loop(self):
        repeat_until_stopped = self.repeat_mode_var.get() == 2
        max_cycles = int(self.repeat_times_var.get() or 1)
        cycle_count = 0
        while self.running:
            for target in list(self.targets):
                if not self.running:
                    break
                cx = int(target.x + target.radius)
                cy = int(target.y + target.radius)
                self.mouse.position = (cx, cy)
                time.sleep(0.025)
                if not self.running:
                    break
                self.mouse.press(Button.left)
                time.sleep(0.015)
                self.mouse.release(Button.left)
                end_t = time.time() + target.interval
                while self.running and time.time() < end_t:
                    time.sleep(min(0.05, max(0.0, end_t - time.time())))
            cycle_count += 1
            if not repeat_until_stopped and cycle_count >= max_cycles:
                self.root.after(0, self.stop_clicking)
                break

    # --------------------------------------------------------
    #  TECLA GLOBAL
    # --------------------------------------------------------
    def start_keyboard_listener(self):
        def on_press(key):
            if key == self.hotkey:
                if self.running:
                    self.root.after(0, self.stop_clicking)
                else:
                    self.root.after(0, self.start_clicking)

        self.listener = keyboard.Listener(on_press=on_press)
        self.listener.start()

    def start_hotkey_listen(self):
        if self.hotkey_listening:
            return
        self.hotkey_listening = True
        self.btn_hotkey.config(text="Presiona tecla...")

        def on_press(key):
            if not self.hotkey_listening:
                return False
            self.hotkey = key
            try:
                self.hotkey_name = key.name.upper() if hasattr(key, "name") else str(key)
            except Exception:
                self.hotkey_name = str(key)
            self.hotkey_listening = False
            self.root.after(0, lambda: self.btn_hotkey.config(text=f"Tecla: {self.hotkey_name}"))
            return False

        keyboard.Listener(on_press=on_press).start()

    # --------------------------------------------------------
    #  DONAR UN CAFÉ
    # --------------------------------------------------------
    def show_donate_qr(self):
        qr_path = resource_path(QR_FILE)
        if not os.path.exists(qr_path):
            messagebox.showwarning("Donar un Café", f"No se encontró la imagen '{QR_FILE}' en la carpeta del programa.")
            return

        dlg = tk.Toplevel(self.root)
        dlg.title("Donar un Café")
        dlg.resizable(False, False)
        dlg.transient(self.root)

        try:
            photo = tk.PhotoImage(file=qr_path)
            max_dim = 200
            factor = max(1, max(photo.width() // max_dim, photo.height() // max_dim))
            if factor > 1:
                photo = photo.subsample(factor, factor)

            lbl = ttk.Label(dlg, image=photo)
            lbl.image = photo
            lbl.pack(padx=10, pady=10)
        except Exception as e:
            messagebox.showerror("Error al cargar imagen", f"No se pudo mostrar {QR_FILE}:\n{e}")
            dlg.destroy()
            return

        click_state = {"count": 0}

        def on_qr_click(event=None):
            click_state["count"] += 1
            if click_state["count"] >= 5:
                dlg.destroy()

        lbl.bind("<Button-1>", on_qr_click)

        dlg.update_idletasks()
        w = dlg.winfo_reqwidth()
        h = dlg.winfo_reqheight()
        sw = dlg.winfo_screenwidth()
        sh = dlg.winfo_screenheight()
        x = (sw - w) // 2
        y = (sh - h) // 2
        dlg.geometry(f"+{x}+{y}")

        dlg.bind("<Escape>", lambda e: dlg.destroy())
        dlg.lift()
        dlg.focus_set()

    # --------------------------------------------------------
    #  AYUDA
    # --------------------------------------------------------
    def show_help(self):
        messagebox.showinfo(
            "Ayuda - Auto Clicker",
            "Barra flotante:\n"
            "• Triángulo azul / Cuadrado rojo: inicia o detiene los clics.\n"
            "• Rueda dentada: muestra u oculta esta ventana de configuración.\n"
            "• Flechas cruzadas: arrastra la barra flotante por la pantalla.\n"
            "• Clic derecho en la barra: menú para mostrar/ocultar o salir.\n\n"
            "Configuración:\n"
            "1. Define Min/Seg arriba y pulsa 'Agregar clic'.\n"
            "2. Selecciona una fila de la lista para editar su tiempo.\n"
            "3. Arrastra los círculos en pantalla; doble clic sobre un círculo lo elimina.\n"
            "4. 'Salvar config.' guarda en autoclick_config.txt.\n"
            "5. Play o tecla F7 inicia; Stop detiene.\n"
        )


if __name__ == "__main__":
    root = tk.Tk()
    app = AutoClickerApp(root)
    root.mainloop()