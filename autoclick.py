import tkinter as tk
from tkinter import ttk, messagebox
import threading
import time
from pynput.mouse import Button, Controller
from pynput import keyboard


class AutoClickerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Auto Clic 1.0")
        self.root.geometry("460x360")
        self.root.resizable(False, False)

        # Variables del ratón y control
        self.mouse = Controller()
        self.running = False
        self.click_thread = None
        self.listener = None

        # Variables de la interfaz
        self.hours_var = tk.StringVar(value="0")
        self.mins_var = tk.StringVar(value="0")
        self.secs_var = tk.StringVar(value="0")
        self.ms_var = tk.StringVar(value="100")

        self.mouse_button_var = tk.StringVar(value="Izquierdo")
        self.click_type_var = tk.StringVar(value="Simple")

        self.repeat_mode_var = tk.IntVar(value=2)  # 1: Veces, 2: Hasta detener
        self.repeat_times_var = tk.StringVar(value="1")

        self.cursor_mode_var = tk.IntVar(value=1)  # 1: Actual, 2: Seleccionar
        self.pos_x_var = tk.StringVar(value="0")
        self.pos_y_var = tk.StringVar(value="0")

        self.picked_x = 0
        self.picked_y = 0
        self.picking = False

        self.build_ui()
        self.update_cursor_position()
        self.start_keyboard_listener()

    def build_ui(self):
        # --- Intervalo de clic ---
        frame_interval = ttk.LabelFrame(self.root, text="Intervalo de clic")
        frame_interval.place(x=15, y=10, width=430, height=60)

        ttk.Entry(frame_interval, textvariable=self.hours_var, width=6).place(
            x=10, y=10
        )
        ttk.Label(frame_interval, text="horas").place(x=55, y=12)

        ttk.Entry(frame_interval, textvariable=self.mins_var, width=6).place(
            x=105, y=10
        )
        ttk.Label(frame_interval, text="minutos").place(x=150, y=12)

        ttk.Entry(frame_interval, textvariable=self.secs_var, width=6).place(
            x=195, y=10
        )
        ttk.Label(frame_interval, text="segundos").place(x=240, y=12)

        ttk.Entry(frame_interval, textvariable=self.ms_var, width=6).place(x=285, y=10)
        ttk.Label(frame_interval, text="milisegundos").place(x=335, y=12)

        # --- Opciones de clic ---
        frame_options = ttk.LabelFrame(self.root, text="Opciones de clic")
        frame_options.place(x=15, y=80, width=210, height=85)

        ttk.Label(frame_options, text="Botón del ratón:").place(x=10, y=15)
        ttk.Combobox(
            frame_options,
            textvariable=self.mouse_button_var,
            values=["Izquierdo", "Derecho", "Medio"],
            state="readonly",
            width=12,
        ).place(x=95, y=12)

        ttk.Label(frame_options, text="Tipo de clic:").place(x=10, y=45)
        ttk.Combobox(
            frame_options,
            textvariable=self.click_type_var,
            values=["Simple", "Doble"],
            state="readonly",
            width=12,
        ).place(x=95, y=42)

        # --- Repetición de clic ---
        frame_repeat = ttk.LabelFrame(self.root, text="Repetición de clic")
        frame_repeat.place(x=235, y=80, width=210, height=85)

        ttk.Radiobutton(
            frame_repeat, text="Repetir", variable=self.repeat_mode_var, value=1
        ).place(x=10, y=12)
        spin = ttk.Spinbox(
            frame_repeat,
            from_=1,
            to=999999,
            textvariable=self.repeat_times_var,
            width=7,
        )
        spin.place(x=85, y=12)
        ttk.Label(frame_repeat, text="veces").place(x=150, y=12)

        ttk.Radiobutton(
            frame_repeat,
            text="Repetir hasta detener",
            variable=self.repeat_mode_var,
            value=2,
        ).place(x=10, y=42)

        # --- Posición del cursor ---
        frame_cursor = ttk.LabelFrame(self.root, text="Posición del cursor")
        frame_cursor.place(x=15, y=175, width=430, height=65)

        ttk.Radiobutton(
            frame_cursor,
            text="Ubicación actual",
            variable=self.cursor_mode_var,
            value=1,
        ).place(x=10, y=15)
        ttk.Radiobutton(
            frame_cursor, text="", variable=self.cursor_mode_var, value=2
        ).place(x=155, y=15)

        btn_pick = ttk.Button(
            frame_cursor, text="Seleccionar ubicación", command=self.enable_pick
        )
        btn_pick.place(x=175, y=10, width=110, height=25)

        ttk.Label(frame_cursor, text="X").place(x=300, y=15)
        entry_x = ttk.Entry(
            frame_cursor, textvariable=self.pos_x_var, width=6, state="readonly"
        )
        entry_x.place(x=315, y=10)

        ttk.Label(frame_cursor, text="Y").place(x=365, y=15)
        entry_y = ttk.Entry(
            frame_cursor, textvariable=self.pos_y_var, width=6, state="readonly"
        )
        entry_y.place(x=380, y=10)

        # --- Botones inferiores ---
        self.btn_start = ttk.Button(
            self.root, text="Iniciar (F6)", command=self.start_clicking
        )
        self.btn_start.place(x=15, y=250, width=210, height=40)

        self.btn_stop = ttk.Button(
            self.root, text="Detener (F6)", command=self.stop_clicking, state="disabled"
        )
        self.btn_stop.place(x=235, y=250, width=210, height=40)

        btn_hotkey = ttk.Button(
            self.root,
            text="Configurar tecla",
            command=lambda: messagebox.showinfo(
                "Atajo de teclado", "La tecla configurada es F6 para iniciar/detener."
            ),
        )
        btn_hotkey.place(x=15, y=300, width=210, height=40)

        btn_help = ttk.Button(
            self.root,
            text="¿Ayuda? >>",
            command=lambda: messagebox.showinfo(
                "Ayuda",
                "Selecciona 'Ubicación actual' para hacer clic mientras mueves el ratón.",
            ),
        )
        btn_help.place(x=235, y=300, width=210, height=40)

    def update_cursor_position(self):
        if not self.picking:
            x, y = self.mouse.position
            self.pos_x_var.set(str(int(x)))
            self.pos_y_var.set(str(int(y)))
        else:
            # Cuando está en modo Seleccionar, al hacer clic guarda la posición
            if self.mouse.pressed(Button.left):
                self.picked_x, self.picked_y = self.mouse.position
                self.pos_x_var.set(str(int(self.picked_x)))
                self.pos_y_var.set(str(int(self.picked_y)))
                self.cursor_mode_var.set(2)
                self.picking = False
                self.btn_start.config(text="Iniciar (F6)")
        self.root.after(50, self.update_cursor_position)

    def enable_pick(self):
        self.picking = True
        self.btn_start.config(text="Haz clic en pantalla...")

    def get_interval(self):
        try:
            h = int(self.hours_var.get() or 0)
            m = int(self.mins_var.get() or 0)
            s = int(self.secs_var.get() or 0)
            ms = int(self.ms_var.get() or 0)
            return h * 3600 + m * 60 + s + ms / 1000.0
        except ValueError:
            return 0.1

    def start_clicking(self):
        if self.running or self.picking:
            return
        self.running = True
        self.btn_start.config(state="disabled")
        self.btn_stop.config(state="normal")
        self.click_thread = threading.Thread(target=self.click_loop, daemon=True)
        self.click_thread.start()

    def stop_clicking(self):
        if not self.running:
            return
        self.running = False
        self.btn_start.config(state="normal")
        self.btn_stop.config(state="disabled")

    def click_loop(self):
        interval = self.get_interval()

        # Configurar botón (claves en español, coinciden con el Combobox)
        btn_map = {
            "Izquierdo": Button.left,
            "Derecho": Button.right,
            "Medio": Button.middle,
        }
        button = btn_map.get(self.mouse_button_var.get(), Button.left)
        clicks_per_cycle = 2 if self.click_type_var.get() == "Doble" else 1

        # Configurar repeticiones
        max_repeats = int(self.repeat_times_var.get() or 1)
        repeat_until_stopped = self.repeat_mode_var.get() == 2

        # Configurar posición
        use_current_location = self.cursor_mode_var.get() == 1
        target_x, target_y = self.picked_x, self.picked_y

        count = 0
        start_time = time.time()

        while self.running:
            if not use_current_location:
                self.mouse.position = (target_x, target_y)

            for _ in range(clicks_per_cycle):
                if not self.running:
                    break
                self.mouse.click(button)
                time.sleep(0.01)  # Pequeña pausa para doble clic

            count += 1
            if not repeat_until_stopped and count >= max_repeats:
                self.root.after(0, self.stop_clicking)
                break

            # Esperar el intervalo exacto
            elapsed = time.time() - start_time
            sleep_time = interval - (elapsed % interval) if interval > 0 else 0
            time.sleep(max(0.001, sleep_time))

    def start_keyboard_listener(self):
        def on_press(key):
            if key == keyboard.Key.f6:
                if self.running:
                    self.root.after(0, self.stop_clicking)
                else:
                    self.root.after(0, self.start_clicking)

        self.listener = keyboard.Listener(on_press=on_press)
        self.listener.start()


if __name__ == "__main__":
    root = tk.Tk()
    app = AutoClickerApp(root)
    root.mainloop()
