"""Interfaz de gestión de archivos y distribución de almacenamiento."""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
import sys
import threading
import json
import queue
import math
from datetime import datetime
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from src.storage_simulation import distribute
from src.api_upload import upload_file
from src.api_config import API_KEY, API_URL

MIB = 1024 * 1024
REFRESH_MS = 30000


def parse_disk_state(data):
    disks = data["disks"]
    if not isinstance(disks, list) or not disks:
        raise ValueError("Se requiere una lista de discos")
    capacities = [float(d["capacity_mib"]) for d in disks]
    occupied = [float(d["used_mib"]) for d in disks]
    if any(not math.isfinite(c) or c <= 0 for c in capacities):
        raise ValueError("Las capacidades deben ser positivas y finitas")
    if any(not math.isfinite(u) or u < 0 or u > c for u, c in zip(occupied, capacities)):
        raise ValueError("La ocupación debe estar entre cero y la capacidad")
    if len(set(capacities)) != 1:
        raise ValueError("Esta versión requiere capacidades iguales por disco")
    return capacities[0], occupied

class Dashboard(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Bin Packing | Gestión de almacenamiento")
        self.geometry("900x720")
        self.capacity = tk.StringVar(value="")
        self.occupied_value = tk.StringVar(value="")
        self.method = tk.StringVar(value="FFD")
        self.files = []
        self.plan = None
        self.plan_signature = None
        self.running = False
        self.selected_paths = []
        self.upload_results = queue.Queue()
        self.calculation_results = queue.Queue()
        self.calculating = False
        self.upload_button = None
        self.api_url = tk.StringVar(value=API_URL)
        self.api_results = queue.Queue()
        self.api_pending = False
        self.last_api_state = None
        self.api_available = False
        self.api_status = tk.StringVar(value="Consultando API…")
        frame = ttk.Frame(self, padding=18)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Gestión de almacenamiento", font=("Segoe UI", 20, "bold")).pack(anchor="w")
        ttk.Label(frame, text="Almacenamiento AWS · tamaños en MiB").pack(anchor="w", pady=(0, 12))
        api_bar = ttk.Frame(frame)
        api_bar.pack(fill="x", pady=(0, 6))
        ttk.Label(api_bar, text="API").pack(side="left")
        ttk.Entry(api_bar, textvariable=self.api_url, state="readonly").pack(side="left", fill="x", expand=True, padx=8)
        ttk.Button(api_bar, text="Actualizar AWS", command=self.refresh_api).pack(side="left")
        ttk.Label(frame, textvariable=self.api_status).pack(anchor="w", pady=(0, 8))
        controls = ttk.Frame(frame)
        controls.pack(fill="x")
        ttk.Label(controls, text="Capacidad por disco (MiB)").pack(side="left")
        ttk.Entry(controls, textvariable=self.capacity, width=12, state="readonly").pack(side="left", padx=8)
        ttk.Label(controls, text="Algoritmo").pack(side="left")
        ttk.Combobox(controls, textvariable=self.method, values=("FFD", "BFD", "Exacto"), state="readonly", width=10).pack(side="left", padx=8)
        ttk.Label(frame, text="Ocupación por disco informada por AWS (MiB)").pack(anchor="w", pady=(14, 2))
        self.occupied = ttk.Entry(frame, textvariable=self.occupied_value, state="readonly")
        self.occupied.pack(fill="x")
        ttk.Label(frame, text="Nuevos archivos (tamaños en MiB separados por comas)").pack(anchor="w", pady=(14, 2))
        self.sizes = ttk.Entry(frame)
        self.sizes.insert(0, "35,30,20,15,10")
        self.sizes.pack(fill="x")
        buttons = ttk.Frame(frame)
        buttons.pack(fill="x", pady=12)
        ttk.Button(buttons, text="Seleccionar archivos locales", command=self.select).pack(side="left")
        self.calculate_button = ttk.Button(buttons, text="Calcular distribución", command=self.calculate, state="disabled")
        self.calculate_button.pack(side="left", padx=8)
        self.upload_button = ttk.Button(frame, text="Subir archivos del plan", command=self.start_upload, state="disabled")
        self.upload_button.pack(anchor="w", pady=(0, 6))
        self.selection = ttk.Label(frame, text="Selecciona archivos locales o ingresa tamaños")
        self.selection.pack(anchor="w")
        results_panel = ttk.Frame(frame)
        results_panel.pack(fill="both", expand=True, pady=12)
        self.results_canvas = tk.Canvas(results_panel, highlightthickness=0)
        scrollbar = ttk.Scrollbar(results_panel, orient="vertical", command=self.results_canvas.yview)
        self.results_canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.results_canvas.pack(side="left", fill="both", expand=True)
        self.output = ttk.Frame(self.results_canvas)
        self.results_window = self.results_canvas.create_window((0, 0), window=self.output, anchor="nw")
        self.output.bind("<Configure>", lambda event: self.results_canvas.configure(scrollregion=self.results_canvas.bbox("all")))
        self.results_canvas.bind("<Configure>", lambda event: self.results_canvas.itemconfigure(self.results_window, width=event.width))
        self.bind_all("<MouseWheel>", self.scroll_results, add="+")
        self.bind_all("<Button-4>", self.scroll_results, add="+")
        self.bind_all("<Button-5>", self.scroll_results, add="+")
        self.status = ttk.Label(frame, text="Listo")
        self.status.pack(anchor="w")
        self.after(100, self.refresh_api)
        self.after(200, self.check_api_results)
        self.after(200, self.check_upload_results)
        self.after(200, self.check_calculation_results)
        self.after(REFRESH_MS, self.periodic_refresh)

    def scroll_results(self, event):
        widget = self.winfo_containing(event.x_root, event.y_root)
        while widget is not None and widget != self.results_canvas:
            widget = widget.master
        if widget != self.results_canvas:
            return
        if getattr(event, "num", None) == 4:
            direction = -1
        elif getattr(event, "num", None) == 5:
            direction = 1
        else:
            direction = -int(event.delta / 120) if abs(event.delta) >= 120 else (-1 if event.delta > 0 else 1)
        self.results_canvas.yview_scroll(direction, "units")

    def refresh_api(self):
        if self.api_pending:
            return
        url = self.api_url.get().strip()
        self.api_pending = True
        self.api_status.set("Consultando API…")

        def fetch():
            try:
                request = Request(url, headers={"X-API-Key": API_KEY})
                with urlopen(request, timeout=10) as response:
                    data = json.load(response)
                self.api_results.put((parse_disk_state(data), None))
            except HTTPError as exc:
                try:
                    detail = json.loads(exc.read().decode("utf-8")).get("error", str(exc))
                except Exception:
                    detail = str(exc)
                self.api_results.put((None, f"HTTP {exc.code}: {detail}"))
            except (OSError, URLError, ValueError, TypeError, KeyError) as exc:
                self.api_results.put((None, str(exc)))

        threading.Thread(target=fetch, daemon=True).start()

    def check_api_results(self):
        try:
            state, error = self.api_results.get_nowait()
        except queue.Empty:
            pass
        else:
            self.api_pending = False
            if error:
                self.api_available = False
                self.calculate_button.config(state="disabled")
                self.upload_button.config(state="disabled")
                self.plan = None
                self.api_status.set(f"API sin actualizar: {error}")
            else:
                cap, occupied = state
                self.api_available = True
                self.calculate_button.config(state="disabled" if self.calculating else "normal")
                if state == self.last_api_state:
                    self.api_status.set(f"AWS actualizado a las {datetime.now():%H:%M:%S}")
                    self.after(200, self.check_api_results)
                    return
                self.last_api_state = state
                self.capacity.set(str(cap))
                self.occupied_value.set(",".join(map(str, occupied)))
                self.plan = None
                self.upload_button.config(state="disabled")
                for widget in self.output.winfo_children():
                    widget.destroy()
                ttk.Label(self.output, text="Estado actual de AWS", font=("Segoe UI", 14, "bold")).pack(anchor="w")
                for i, used in enumerate(occupied, 1):
                    ttk.Label(self.output, text=f"Disco {i} · {used:g} / {cap:g} MiB · libre {cap-used:g} MiB").pack(anchor="w", pady=(8, 0))
                    ttk.Progressbar(self.output, maximum=cap, value=used).pack(fill="x", pady=3)
                self.api_status.set(f"AWS actualizado a las {datetime.now():%H:%M:%S}")
                self.status.config(text="Estado recibido. Calcula la distribución para ver el plan previsto.")
        self.after(200, self.check_api_results)

    def periodic_refresh(self):
        self.refresh_api()
        self.after(REFRESH_MS, self.periodic_refresh)


    def select(self):
        paths = filedialog.askopenfilenames()
        if paths:
            self.selected_paths = [Path(p) for p in paths]
            self.plan = None
            self.upload_button.config(state="disabled")
            self.files = [(Path(p).name, Path(p).stat().st_size / MIB) for p in paths]
            self.sizes.delete(0, "end")
            self.sizes.insert(0, ",".join(str(size) for _, size in self.files))
            self.selection.config(text=f"{len(paths)} archivos locales seleccionados")


    def calculate(self):
        if self.calculating:
            return
        if not self.api_available or self.last_api_state is None:
            messagebox.showerror("Estado no disponible", "Actualiza AWS antes de calcular.")
            return
        try:
            cap = float(self.capacity.get())
            occupied = tuple(float(v.strip()) for v in self.occupied.get().split(","))
            sizes = [float(v.strip()) for v in self.sizes.get().split(",") if v.strip()]
            if not math.isfinite(cap) or cap <= 0 or not occupied or any(not math.isfinite(v) or v < 0 or v > cap for v in occupied):
                raise ValueError("Revisa la capacidad y la ocupación inicial")
            if any(not math.isfinite(v) or v <= 0 for v in sizes):
                raise ValueError("Los tamaños deben ser positivos")
            files = list(self.files) if self.files and sizes == [s for _, s in self.files] else [
                (f"Archivo {i+1}", s) for i, s in enumerate(sizes)]
            free = [cap - v for v in occupied]
            method = self.method.get()
            signature = self.current_signature()
        except ValueError as exc:
            messagebox.showerror("No se pudo calcular", str(exc))
            return
        self.calculating = True
        self.plan = None
        self.calculate_button.config(state="disabled")
        self.upload_button.config(state="disabled")
        self.status.config(text=f"Calculando {method}…")
        self.comparison_values = {}
        self.comparison_label = None

        def worker():
            plans, failures = {}, {}
            order = [method] + [m for m in ("FFD", "BFD", "Exacto") if m != method]
            try:
                for current in order:
                    try:
                        plans[current] = distribute(files, free, current)
                    except (ValueError, TimeoutError) as exc:
                        failures[current] = str(exc)
                    result = sum(bool(b) for b in plans[current]) if current in plans else failures.get(current)
                    self.calculation_results.put(("comparison", (signature, current, result)))
                    if current == method:
                        self.calculation_results.put(("selected", (signature, occupied, cap, method, plans.get(method), failures.get(method))))
            except Exception as exc:
                self.calculation_results.put(("error", str(exc)))
            finally:
                self.calculation_results.put(("done", None))

        threading.Thread(target=worker, daemon=True).start()

    def current_signature(self):
        return (self.capacity.get(), self.occupied.get(), self.sizes.get(), self.method.get(), self.api_url.get())

    def check_calculation_results(self):
        try:
            while True:
                kind, data = self.calculation_results.get_nowait()
                if kind == "comparison":
                    signature, method, result = data
                    if signature == self.current_signature():
                        self.comparison_values[method] = result
                        if self.comparison_label is not None:
                            self.comparison_label.config(text=self.comparison_text())
                elif kind == "selected":
                    signature, occupied, cap, method, plan, failure = data
                    if signature != self.current_signature() or not self.api_available:
                        self.status.config(text="Los datos cambiaron. Calcula nuevamente.")
                        continue
                    if failure:
                        self.status.config(text=f"{method}: {failure}")
                        messagebox.showwarning("Resultado no disponible", failure)
                        continue
                    self.show_plan(occupied, cap, method, plan)
                    self.plan = plan
                    self.plan_signature = signature
                    sizes = [float(v.strip()) for v in self.sizes.get().split(",") if v.strip()]
                    can_upload = bool(plan and self.selected_paths and sizes == [s for _, s in self.files])
                    self.upload_button.config(state="normal" if can_upload else "disabled")
                    self.status.config(text=f"Plan {method} calculado.")
                elif kind == "error":
                    self.status.config(text=f"Error de cálculo: {data}")
                elif kind == "done":
                    self.calculating = False
                    self.calculate_button.config(state="normal" if self.api_available else "disabled")
        except queue.Empty:
            pass
        self.after(200, self.check_calculation_results)

    def comparison_text(self):
        return "Comparación de discos utilizados: " + " · ".join(
            f"{m}: {self.comparison_values.get(m, 'pendiente')}" for m in ("FFD", "BFD", "Exacto"))

    def show_plan(self, occupied, cap, method, plan):
        for widget in self.output.winfo_children():
            widget.destroy()
        ttk.Label(self.output, text=f"Ocupación prevista · {method}", font=("Segoe UI", 14, "bold")).pack(anchor="w")
        for i, assigned in enumerate(plan):
            total = occupied[i] + sum(size for _, size in assigned)
            ttk.Label(self.output, text=f"Disco {i+1} · {total:.2f} / {cap:g} MiB").pack(anchor="w", pady=(8, 0))
            ttk.Progressbar(self.output, maximum=cap, value=total).pack(fill="x", pady=3)
            names = ", ".join(f"{name} ({size:.2f})" for name, size in assigned[:20])
            if len(assigned) > 20:
                names += f" y {len(assigned)-20} más"
            ttk.Label(self.output, text="Nuevos: " + (names or "ninguno"), wraplength=760).pack(anchor="w")
        ttk.Separator(self.output).pack(fill="x", pady=10)
        self.comparison_label = ttk.Label(self.output, text=self.comparison_text(), wraplength=760)
        self.comparison_label.pack(anchor="w")

    def start_upload(self):
        if self.running or not self.plan or not self.selected_paths:
            return
        signature = (self.capacity.get(), self.occupied.get(), self.sizes.get(), self.method.get(), self.api_url.get())
        if signature != self.plan_signature:
            messagebox.showerror("Plan desactualizado", "Calcula la distribución nuevamente antes de subir.")
            self.upload_button.config(state="disabled")
            return
        if not messagebox.askyesno("Confirmar subida", "¿Enviar los archivos locales a los discos del plan mostrado?"):
            return
        # Las claves distinguen archivos con el mismo nombre en carpetas distintas.
        available = {}
        for path in self.selected_paths:
            try:
                size = path.stat().st_size / MIB
            except OSError as exc:
                messagebox.showerror("Archivo no disponible", str(exc))
                return
            available.setdefault((path.name, size), []).append(path)
        jobs = []
        for disk, assigned in enumerate(self.plan, 1):
            for item in assigned:
                if not available.get(item):
                    messagebox.showerror("Plan inválido", "Selecciona los archivos y calcula nuevamente.")
                    return
                jobs.append((disk, available[item].pop(0)))
        url = self.api_url.get().strip()
        self.running = True
        self.upload_button.config(state="disabled")

        def worker():
            try:
                for disk, path in jobs:
                    self.upload_results.put(("progress", f"Enviando {path.name} al disco {disk}…"))
                    upload_file(url, disk, path)
                    self.upload_results.put(("progress", f"Enviado {path.name} al disco {disk}"))
            except (OSError, ValueError) as exc:
                self.upload_results.put(("error", str(exc)))
            finally:
                self.upload_results.put(("done", ""))

        threading.Thread(target=worker, daemon=True).start()

    def check_upload_results(self):
        try:
            while True:
                kind, message = self.upload_results.get_nowait()
                if kind == "progress":
                    self.status.config(text=message)
                elif kind == "error":
                    messagebox.showerror("Subida interrumpida", message + "\nRevisa los archivos ya enviados antes de repetir.")
                elif kind == "done":
                    self.running = False
                    self.plan = None
                    self.upload_button.config(state="disabled")
                    self.refresh_api()
        except queue.Empty:
            pass
        self.after(200, self.check_upload_results)

if __name__ == "__main__":
    Dashboard().mainloop()

