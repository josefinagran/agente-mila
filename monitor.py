import threading
import time
import tkinter as tk
import subprocess
import sys
import os
import re
import psutil
import ctypes
import ctypes.wintypes
from datetime import datetime

def obtener_titulos_firefox():
    """
    Lee todos los titulos de ventanas de Firefox usando Windows API.
    Funciona aunque Firefox este en segundo plano.
    """
    titulos = []
    
    EnumWindows = ctypes.windll.user32.EnumWindows
    GetWindowText = ctypes.windll.user32.GetWindowTextW
    GetWindowTextLength = ctypes.windll.user32.GetWindowTextLengthW
    IsWindowVisible = ctypes.windll.user32.IsWindowVisible
    GetWindowThreadProcessId = ctypes.windll.user32.GetWindowThreadProcessId

    pids_firefox = set()
    for proc in psutil.process_iter(['pid', 'name']):
        try:
            if 'firefox' in proc.info['name'].lower():
                pids_firefox.add(proc.info['pid'])
        except:
            pass

    if not pids_firefox:
        return []

    def callback(hwnd, _):
        if IsWindowVisible(hwnd):
            pid = ctypes.wintypes.DWORD()
            GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value in pids_firefox:
                largo = GetWindowTextLength(hwnd)
                if largo > 0:
                    buf = ctypes.create_unicode_buffer(largo + 1)
                    GetWindowText(hwnd, buf, largo + 1)
                    titulos.append(buf.value)
        return True

    WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.wintypes.HWND, ctypes.wintypes.LPARAM)
    EnumWindows(WNDENUMPROC(callback), 0)
    return titulos

def detectar_whatsapp():
    """
    Busca WhatsApp en todos los titulos de Firefox.
    Retorna: (tiene_mensajes_nuevos, cantidad, titulo)
    """
    try:
        titulos = obtener_titulos_firefox()
        for titulo in titulos:
            if "WhatsApp Business" in titulo:
                numeros = re.findall(r'\((\d+)\)', titulo)
                if numeros:
                    return True, int(numeros[0]), titulo
                else:
                    return False, 0, titulo
        return False, 0, ""
    except Exception as e:
        return False, 0, "Error: " + str(e)

class MonitorApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Monitor WA")
        self.root.geometry("340x520")
        self.root.configure(bg="#1a1a1a")
        self.root.resizable(False, False)
        self.monitoreando = False
        self.alerta_abierta = False
        self.ultimo_count = 0
        self.construir_ui()

    def construir_ui(self):
        header = tk.Frame(self.root, bg="#1a1a1a")
        header.pack(fill="x", padx=14, pady=(14,6))
        tk.Label(header, text="Monitor de WhatsApp", bg="#1a1a1a", fg="#ffffff",
                 font=("Segoe UI", 13, "bold")).pack(side="left")
        self.lbl_estado = tk.Label(header, text="Inactivo", bg="#1a1a1a", fg="#666666",
                                    font=("Segoe UI", 11))
        self.lbl_estado.pack(side="right")

        self.canvas_pulso = tk.Canvas(self.root, width=12, height=12,
                                       bg="#1a1a1a", highlightthickness=0)
        self.canvas_pulso.pack(pady=(0,6))
        self.circulo = self.canvas_pulso.create_oval(2, 2, 10, 10, fill="#444444", outline="")

        tk.Frame(self.root, bg="#2a2a2a", height=1).pack(fill="x", padx=14, pady=4)

        tk.Label(self.root,
                 text="Lee los titulos de Firefox en segundo plano.\nFunciona aunque estes en otra pestana.",
                 bg="#1a1a1a", fg="#888888", font=("Segoe UI", 10), justify="center").pack(pady=(8,4))

        fr_int = tk.Frame(self.root, bg="#1a1a1a")
        fr_int.pack(fill="x", padx=14, pady=6)
        tk.Label(fr_int, text="Escanear cada:", bg="#1a1a1a", fg="#aaaaaa",
                 font=("Segoe UI", 11)).pack(side="left")
        self.intervalo_var = tk.IntVar(value=5)
        self.lbl_intervalo = tk.Label(fr_int, text="5s", bg="#1a1a1a", fg="#ffffff",
                                       font=("Segoe UI", 11, "bold"), width=4)
        self.lbl_intervalo.pack(side="right")
        tk.Scale(fr_int, from_=3, to=30, orient="horizontal", variable=self.intervalo_var,
                 bg="#1a1a1a", fg="#aaaaaa", troughcolor="#2a2a2a", highlightthickness=0,
                 showvalue=False,
                 command=lambda v: self.lbl_intervalo.config(text=str(int(float(v)))+"s")
                 ).pack(side="right", fill="x", expand=True, padx=8)

        self.btn_monitor = tk.Button(self.root, text="Activar monitor",
                                      command=self.toggle_monitor,
                                      bg="#1D9E75", fg="#ffffff", relief="flat",
                                      font=("Segoe UI", 12, "bold"), cursor="hand2",
                                      pady=10, bd=0, activebackground="#0F6E56",
                                      activeforeground="#ffffff")
        self.btn_monitor.pack(fill="x", padx=14, pady=(10,6))

        tk.Button(self.root, text="Abrir asistente de mensajes",
                  command=self.abrir_asistente,
                  bg="#2a2a2a", fg="#aaaaaa", relief="flat", font=("Segoe UI", 11),
                  cursor="hand2", pady=8, bd=0, activebackground="#3a3a3a",
                  activeforeground="#ffffff").pack(fill="x", padx=14, pady=(0,10))

        tk.Frame(self.root, bg="#2a2a2a", height=1).pack(fill="x", padx=14, pady=4)

        self.lbl_wa = tk.Label(self.root, text="WhatsApp: buscando...",
                                bg="#1a1a1a", fg="#444444", font=("Segoe UI", 10))
        self.lbl_wa.pack(anchor="w", padx=14, pady=(6,0))

        self.lbl_msgs = tk.Label(self.root, text="Mensajes nuevos: --",
                                  bg="#1a1a1a", fg="#444444", font=("Segoe UI", 10))
        self.lbl_msgs.pack(anchor="w", padx=14, pady=(2,6))

        tk.Label(self.root, text="Actividad reciente", bg="#1a1a1a", fg="#aaaaaa",
                 font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=14, pady=(4,4))

        self.txt_log = tk.Text(self.root, height=7, bg="#111111", fg="#555555",
                                relief="flat", font=("Segoe UI", 10), bd=6,
                                wrap="word", state="disabled")
        self.txt_log.pack(fill="both", expand=True, padx=14, pady=(0,14))

        self.log("Monitor listo. Esperando activacion...")

    def log(self, texto):
        hora = datetime.now().strftime("%H:%M:%S")
        self.txt_log.config(state="normal")
        self.txt_log.insert("1.0", "[" + hora + "] " + texto + "\n")
        self.txt_log.config(state="disabled")

    def toggle_monitor(self):
        if not self.monitoreando:
            self.monitoreando = True
            self.btn_monitor.config(text="Detener monitor", bg="#993C1D",
                                     activebackground="#712B13")
            self.lbl_estado.config(text="Activo", fg="#1D9E75")
            self.log("Monitor activado.")
            threading.Thread(target=self.loop_monitor, daemon=True).start()
            self.animar_pulso()
        else:
            self.monitoreando = False
            self.btn_monitor.config(text="Activar monitor", bg="#1D9E75",
                                     activebackground="#0F6E56")
            self.lbl_estado.config(text="Inactivo", fg="#666666")
            self.canvas_pulso.itemconfig(self.circulo, fill="#444444")
            self.lbl_wa.config(text="WhatsApp: --", fg="#444444")
            self.lbl_msgs.config(text="Mensajes nuevos: --", fg="#444444")
            self.log("Monitor detenido.")

    def animar_pulso(self):
        if not self.monitoreando:
            return
        color = self.canvas_pulso.itemcget(self.circulo, "fill")
        self.canvas_pulso.itemconfig(self.circulo,
                                      fill="#1D9E75" if color == "#444444" else "#444444")
        self.root.after(800, self.animar_pulso)

    def loop_monitor(self):
        while self.monitoreando:
            intervalo = self.intervalo_var.get()
            tiene, cantidad, titulo = detectar_whatsapp()

            if titulo:
                self.root.after(0, lambda t=titulo: self.lbl_wa.config(
                    text="WA: " + t[:38], fg="#1D9E75"))
            else:
                self.root.after(0, lambda: self.lbl_wa.config(
                    text="WhatsApp: no encontrado", fg="#666666"))

            if tiene:
                self.root.after(0, lambda c=cantidad: self.lbl_msgs.config(
                    text="Mensajes nuevos: " + str(c), fg="#EF9F27"))
                if cantidad != self.ultimo_count and not self.alerta_abierta:
                    self.ultimo_count = cantidad
                    self.log("Nuevo mensaje detectado! Count: " + str(cantidad))
                    self.root.after(0, lambda c=cantidad: self.mostrar_alerta(c))
            else:
                self.ultimo_count = 0
                self.root.after(0, lambda: self.lbl_msgs.config(
                    text="Mensajes nuevos: 0", fg="#444444"))

            time.sleep(intervalo)

    def mostrar_alerta(self, cantidad):
        if self.alerta_abierta:
            return
        self.alerta_abierta = True

        alerta = tk.Toplevel(self.root)
        alerta.title("Mensaje nuevo")
        alerta.geometry("320x200")
        alerta.configure(bg="#1a1a1a")
        alerta.lift()
        alerta.focus_force()

        def al_cerrar():
            self.alerta_abierta = False
            alerta.destroy()

        alerta.protocol("WM_DELETE_WINDOW", al_cerrar)

        txt = str(cantidad) + (" mensaje nuevo" if cantidad == 1 else " mensajes nuevos")
        tk.Label(alerta, text=txt, bg="#1a1a1a", fg="#EF9F27",
                 font=("Segoe UI", 14, "bold")).pack(pady=(20,4))
        tk.Label(alerta, text="en WhatsApp Web", bg="#1a1a1a", fg="#ffffff",
                 font=("Segoe UI", 12)).pack(pady=(0,6))
        tk.Label(alerta, text="Abri el asistente para generar\nla respuesta con IA",
                 bg="#1a1a1a", fg="#aaaaaa", font=("Segoe UI", 10),
                 justify="center").pack(pady=(0,14))

        fr = tk.Frame(alerta, bg="#1a1a1a")
        fr.pack(fill="x", padx=20)
        tk.Button(fr, text="Abrir asistente",
                  command=lambda: [self.abrir_asistente(), al_cerrar()],
                  bg="#1D9E75", fg="#ffffff", relief="flat", font=("Segoe UI", 11),
                  cursor="hand2", pady=8, bd=0,
                  activebackground="#0F6E56").pack(side="left", fill="x",
                                                    expand=True, padx=(0,6))
        tk.Button(fr, text="Ignorar", command=al_cerrar,
                  bg="#2a2a2a", fg="#aaaaaa", relief="flat", font=("Segoe UI", 11),
                  cursor="hand2", pady=8, bd=0,
                  activebackground="#3a3a3a").pack(side="left", fill="x", expand=True)

        self.log("Alerta mostrada: " + str(cantidad) + " mensajes.")

    def abrir_asistente(self):
        ruta = os.path.join(os.path.dirname(os.path.abspath(__file__)), "asistente.py")
        if os.path.exists(ruta):
            subprocess.Popen([sys.executable, ruta])
            self.log("Asistente abierto.")
        else:
            self.log("Error: no encontro asistente.py")

    def ejecutar(self):
        self.root.mainloop()

if __name__ == "__main__":
    app = MonitorApp()
    app.ejecutar()
