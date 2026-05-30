from config import ANTHROPIC_API_KEY, NOTION_TOKEN_V2
import anthropic
import tkinter as tk
from tkinter import ttk, scrolledtext
import threading
import pyperclip
import os
from datetime import datetime
from PIL import ImageGrab
import pytesseract
import requests

pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

NOTION_HEADERS = None

def init_notion():
    global NOTION_HEADERS
    NOTION_HEADERS = {
        "Cookie": "token_v2=" + NOTION_TOKEN_V2,
        "Content-Type": "application/json",
        "notion-client-version": "23.13.20260404.1601"
    }

def extraer_id_de_url(url):
    parte = url.rstrip("/").split("-")[-1]
    if len(parte) == 32:
        return parte[:8] + "-" + parte[8:12] + "-" + parte[12:16] + "-" + parte[16:20] + "-" + parte[20:]
    return parte

def get_text(prop):
    try:
        return str(prop[0][0]) if prop and prop[0] else ""
    except:
        return ""

def get_link(prop):
    try:
        if len(prop[0]) > 1 and isinstance(prop[0][1], list):
            return prop[0][1][0][1]
        return prop[0][0]
    except:
        return ""

def leer_ficha_notion(url_ficha):
    page_id = extraer_id_de_url(url_ficha)
    r = requests.post("https://www.notion.so/api/v3/loadPageChunk",
        headers=NOTION_HEADERS,
        json={"pageId": page_id, "limit": 100, "chunkNumber": 0,
              "cursor": {"stack": []}, "verticalColumns": False})
    if r.status_code != 200:
        return None
    blocks = r.json().get("recordMap", {}).get("block", {})
    mejor_props = {}
    max_props = 0
    for bid, bdata in blocks.items():
        v = bdata.get("value", {}).get("value", {})
        props = v.get("properties", {})
        if len(props) > max_props:
            max_props = len(props)
            mejor_props = props
    if not mejor_props:
        return None
    nombre = get_text(mejor_props.get("title", []))
    nombre_limpio = nombre
    partes = nombre.split(".")
    if len(partes) > 2:
        nombre_limpio = ".".join(partes[2:]).strip()
    typeform_url = get_link(mejor_props.get("DZtu", []))
    drive_url = get_link(mejor_props.get("D@Qo", []))
    return {
        "nombre": nombre,
        "nombre_limpio": nombre_limpio,
        "telefono": get_text(mejor_props.get("<onO", [])),
        "estado": get_text(mejor_props.get("'!~!", [])),
        "drive": drive_url,
        "typeform": typeform_url,
        "comentario": get_text(mejor_props.get("v^mX", [])),
        "tiene_typeform": bool(typeform_url and "http" in typeform_url),
        "tiene_drive": bool(drive_url and "http" in drive_url),
    }

def llamar_claude(prompt, sistema=None):
    try:
        client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
        if not sistema:
            sistema = """Sos un asistente que ayuda a Josefina de la Agencia Adri Rodrigo.
Generá mensajes de WhatsApp con este estilo exacto:
- Saludo: Hola que tal? (sin signo de apertura)
- Tono: informal pero profesional
- Mensajes cortos y directos
- Sin emojis en primer contacto
- Mencionar siempre de donde viene el contacto
Respondé SOLO con el texto del mensaje, sin explicaciones ni comillas."""
        respuesta = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=500,
            system=sistema,
            messages=[{"role": "user", "content": prompt}]
        )
        return respuesta.content[0].text
    except Exception as e:
        return "Error: " + str(e)

historial = []

class AsistenteApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Asistente - Agencia Adri Rodrigo")
        self.root.geometry("520x800")
        self.root.configure(bg="#1a1a1a")
        self.ficha_actual = None
        init_notion()
        self.construir_ui()

    def construir_ui(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TNotebook", background="#1a1a1a", borderwidth=0)
        style.configure("TNotebook.Tab", background="#2a2a2a", foreground="#aaaaaa", padding=[10, 6])
        style.map("TNotebook.Tab", background=[("selected", "#3a3a3a")], foreground=[("selected", "#ffffff")])
        nb = ttk.Notebook(self.root)
        nb.pack(fill="both", expand=True, padx=10, pady=10)
        self.t1 = tk.Frame(nb, bg="#1a1a1a")
        self.t2 = tk.Frame(nb, bg="#1a1a1a")
        self.t3 = tk.Frame(nb, bg="#1a1a1a")
        self.t4 = tk.Frame(nb, bg="#1a1a1a")
        nb.add(self.t1, text="  Notion + Mensaje  ")
        nb.add(self.t2, text="  Resumen Web  ")
        nb.add(self.t3, text="  Historial  ")
        nb.add(self.t4, text="  Config  ")
        self.tab_principal()
        self.tab_resumen()
        self.tab_historial()
        self.tab_config()

    def lbl(self, p, t, c="#aaaaaa", b=False):
        return tk.Label(p, text=t, bg="#1a1a1a", fg=c, font=("Segoe UI", 11, "bold" if b else "normal"))

    def entry(self, p, ph=""):
        e = tk.Entry(p, bg="#2a2a2a", fg="#ffffff", insertbackground="white",
                     relief="flat", font=("Segoe UI", 11), bd=6)
        if ph:
            e.insert(0, ph)
            e.config(fg="#666666")
            e.bind("<FocusIn>", lambda ev, x=e, y=ph: (x.delete(0, "end"), x.config(fg="#ffffff")) if x.get() == y else None)
            e.bind("<FocusOut>", lambda ev, x=e, y=ph: (x.insert(0, y), x.config(fg="#666666")) if x.get() == "" else None)
        return e

    def btn(self, p, t, cmd, bg="#1D9E75", fg="#ffffff"):
        return tk.Button(p, text=t, command=cmd, bg=bg, fg=fg, relief="flat",
                        font=("Segoe UI", 11), cursor="hand2", padx=10, pady=8,
                        bd=0, activebackground=bg, activeforeground=fg)

    def sep(self, p):
        tk.Frame(p, bg="#2a2a2a", height=1).pack(fill="x", padx=14, pady=6)

    def tab_principal(self):
        f = self.t1

        self.lbl(f, "URL de la ficha de Notion", c="#ffffff", b=True).pack(anchor="w", padx=14, pady=(14,2))
        fr_url = tk.Frame(f, bg="#1a1a1a")
        fr_url.pack(fill="x", padx=14, pady=2)
        self.inp_url = self.entry(fr_url, "https://www.notion.so/adrirodrigoagencia/...")
        self.inp_url.pack(side="left", fill="x", expand=True, padx=(0,6))
        self.btn(fr_url, "Cargar ficha", self.cargar_ficha, bg="#534AB7").pack(side="right")

        self.sep(f)

        self.frame_ficha = tk.Frame(f, bg="#1a1a1a")
        self.frame_ficha.pack(fill="x", padx=14, pady=4)

        self.lbl_nombre = tk.Label(self.frame_ficha, text="Cliente: —", bg="#1a1a1a",
                                    fg="#ffffff", font=("Segoe UI", 13, "bold"))
        self.lbl_nombre.pack(anchor="w")

        self.lbl_tel = tk.Label(self.frame_ficha, text="Tel: —", bg="#1a1a1a",
                                 fg="#aaaaaa", font=("Segoe UI", 11))
        self.lbl_tel.pack(anchor="w")

        self.lbl_estado = tk.Label(self.frame_ficha, text="Estado: —", bg="#1a1a1a",
                                    fg="#aaaaaa", font=("Segoe UI", 11))
        self.lbl_estado.pack(anchor="w")

        self.lbl_tf = tk.Label(self.frame_ficha, text="Typeform: —", bg="#1a1a1a",
                                fg="#aaaaaa", font=("Segoe UI", 11))
        self.lbl_tf.pack(anchor="w")

        self.lbl_drv = tk.Label(self.frame_ficha, text="Drive: —", bg="#1a1a1a",
                                 fg="#aaaaaa", font=("Segoe UI", 11))
        self.lbl_drv.pack(anchor="w")

        self.lbl_comentario = tk.Label(self.frame_ficha, text="", bg="#1a1a1a",
                                        fg="#666666", font=("Segoe UI", 10), wraplength=460, justify="left")
        self.lbl_comentario.pack(anchor="w", pady=(4,0))

        self.sep(f)

        self.lbl_siguiente = tk.Label(f, text="Siguiente paso: —", bg="#1a1a1a",
                                       fg="#EF9F27", font=("Segoe UI", 11, "bold"))
        self.lbl_siguiente.pack(anchor="w", padx=14)

        self.btn(f, "Generar mensaje automatico", self.generar_automatico).pack(fill="x", padx=14, pady=(10,4))

        self.lbl(f, "O elegí el tipo de mensaje:", c="#aaaaaa").pack(anchor="w", padx=14, pady=(6,2))
        fr_tipos = tk.Frame(f, bg="#1a1a1a")
        fr_tipos.pack(fill="x", padx=14)
        self.tipo_var = tk.StringVar(value="primer_contacto")
        tipos = [
            ("Primer contacto", "primer_contacto"),
            ("Envio formulario", "envio_formulario"),
            ("Pedir contenido", "pedir_contenido"),
            ("Seguimiento", "seguimiento"),
        ]
        for txt, val in tipos:
            tk.Radiobutton(fr_tipos, text=txt, variable=self.tipo_var, value=val,
                          bg="#1a1a1a", fg="#aaaaaa", selectcolor="#2a2a2a",
                          activebackground="#1a1a1a", font=("Segoe UI", 10)).pack(side="left", padx=4)

        self.btn(f, "Generar mensaje", self.generar_mensaje_manual, bg="#2a2a2a").pack(fill="x", padx=14, pady=4)

        self.lbl(f, "Mensaje generado", c="#ffffff", b=True).pack(anchor="w", padx=14, pady=(8,2))
        self.txt_msg = tk.Text(f, height=6, bg="#2a2a2a", fg="#ffffff",
                               insertbackground="white", relief="flat",
                               font=("Segoe UI", 11), bd=6, wrap="word")
        self.txt_msg.pack(fill="x", padx=14, pady=2)

        fr_btns = tk.Frame(f, bg="#1a1a1a")
        fr_btns.pack(fill="x", padx=14, pady=6)
        self.btn(fr_btns, "Copiar", self.copiar_msg, bg="#2a2a2a").pack(side="left", padx=(0,6))
        self.btn(fr_btns, "Guardar en historial", self.guardar_hist, bg="#534AB7").pack(side="left")

        self.lbl_fb = self.lbl(f, "", c="#1D9E75")
        self.lbl_fb.pack(anchor="w", padx=14)

    def tab_resumen(self):
        f = self.t2
        fr_tf = tk.Frame(f, bg="#1a1a1a")
        fr_tf.pack(fill="x", padx=14, pady=(14,4))
        self.lbl_tf2 = tk.Label(fr_tf, text="Leer Typeform desde pantalla o pegar manualmente",
                                 bg="#1a1a1a", fg="#666666", font=("Segoe UI", 10))
        self.lbl_tf2.pack(side="left")
        self.btn(fr_tf, "Leer pantalla", self.leer_typeform_pantalla, bg="#534AB7").pack(side="right")
        self.lbl(f, "Datos del Typeform", c="#ffffff", b=True).pack(anchor="w", padx=14, pady=(4,2))
        self.txt_tf = tk.Text(f, height=8, bg="#2a2a2a", fg="#aaaaaa",
                              insertbackground="white", relief="flat", font=("Segoe UI", 10), bd=6, wrap="word")
        self.txt_tf.pack(fill="x", padx=14, pady=2)
        self.txt_tf.insert("1.0", "Pega aqui los datos del Typeform o usa Leer pantalla...")
        self.lbl(f, "Tipo de web", c="#ffffff", b=True).pack(anchor="w", padx=14, pady=(10,2))
        self.tipo_web = tk.StringVar(value="ecommerce")
        fr = tk.Frame(f, bg="#1a1a1a")
        fr.pack(fill="x", padx=14)
        for txt, val in [("Ecommerce", "ecommerce"), ("Corporativa", "corporativa"), ("Landing", "landing")]:
            tk.Radiobutton(fr, text=txt, variable=self.tipo_web, value=val,
                          bg="#1a1a1a", fg="#aaaaaa", selectcolor="#2a2a2a",
                          activebackground="#1a1a1a", font=("Segoe UI", 11)).pack(side="left", padx=6)
        self.btn(f, "Armar Resumen Web", self.armar_resumen).pack(fill="x", padx=14, pady=(14,4))
        self.lbl(f, "Resumen para Notion", c="#ffffff", b=True).pack(anchor="w", padx=14, pady=(6,2))
        self.txt_res = tk.Text(f, height=12, bg="#2a2a2a", fg="#ffffff",
                               insertbackground="white", relief="flat", font=("Segoe UI", 10), bd=6, wrap="word")
        self.txt_res.pack(fill="both", expand=True, padx=14, pady=2)
        self.btn(f, "Copiar resumen", self.copiar_res, bg="#2a2a2a").pack(fill="x", padx=14, pady=6)
        self.lbl_res_fb = self.lbl(f, "", c="#1D9E75")
        self.lbl_res_fb.pack(anchor="w", padx=14)

    def tab_historial(self):
        f = self.t3
        self.lbl(f, "Historial de hoy", c="#ffffff", b=True).pack(anchor="w", padx=14, pady=14)
        self.txt_hist = scrolledtext.ScrolledText(f, bg="#2a2a2a", fg="#aaaaaa",
                                                   relief="flat", font=("Segoe UI", 10), bd=6, wrap="word", state="disabled")
        self.txt_hist.pack(fill="both", expand=True, padx=14, pady=4)
        self.btn(f, "Limpiar historial", self.limpiar_hist, bg="#993C1D").pack(padx=14, pady=6)

    def tab_config(self):
        f = self.t4
        self.lbl(f, "API Key de Claude", c="#ffffff", b=True).pack(anchor="w", padx=14, pady=(14,2))
        self.inp_claude_key = self.entry(f, "sk-ant-...")
        self.inp_claude_key.pack(fill="x", padx=14, pady=2)
        self.lbl(f, "Token Notion (token_v2)", c="#ffffff", b=True).pack(anchor="w", padx=14, pady=(10,2))
        self.inp_notion_key = self.entry(f, "v03:eyJ...")
        self.inp_notion_key.pack(fill="x", padx=14, pady=2)
        self.btn(f, "Guardar configuracion", self.guardar_cfg).pack(fill="x", padx=14, pady=(16,4))
        self.lbl_cfg = self.lbl(f, "", c="#1D9E75")
        self.lbl_cfg.pack(anchor="w", padx=14)

    def cargar_ficha(self):
        url = self.inp_url.get().strip()
        if not url or "notion.so" not in url:
            self.lbl_fb.config(text="Ingresa una URL de Notion valida")
            return
        self.lbl_fb.config(text="Cargando ficha...")
        self.root.update()
        def _cargar():
            ficha = leer_ficha_notion(url)
            if not ficha:
                self.root.after(0, lambda: self.lbl_fb.config(text="Error al leer la ficha. Verifica el token."))
                return
            self.ficha_actual = ficha
            estado = ficha.get("estado", "")
            tf = "Si" if ficha.get("tiene_typeform") else "No"
            drv = "Si" if ficha.get("tiene_drive") else "No"
            siguiente = ""
            if "CONTACTAR" in estado.upper():
                siguiente = "Primer contacto pendiente"
            elif "CONTENIDO" in estado.upper():
                if not ficha.get("tiene_typeform"):
                    siguiente = "Enviar formulario Typeform"
                elif not ficha.get("tiene_drive"):
                    siguiente = "Pedir contenido al cliente"
                else:
                    siguiente = "Revisar contenido en Drive"
            elif "ASIGNAR" in estado.upper():
                siguiente = "Listo para asignar a desarrollo"

            def _actualizar():
                self.lbl_nombre.config(text="Cliente: " + ficha.get("nombre_limpio", ficha.get("nombre", "")))
                self.lbl_tel.config(text="Tel: " + ficha.get("telefono", "—"))
                self.lbl_estado.config(text="Estado: " + estado)
                self.lbl_tf.config(text="Typeform: " + tf,
                                   fg="#1D9E75" if ficha.get("tiene_typeform") else "#993C1D")
                self.lbl_drv.config(text="Drive: " + drv,
                                    fg="#1D9E75" if ficha.get("tiene_drive") else "#993C1D")
                comentario = ficha.get("comentario", "")
                if comentario:
                    self.lbl_comentario.config(text="Nota: " + comentario[:150])
                self.lbl_siguiente.config(text="Siguiente paso: " + siguiente)
                self.lbl_fb.config(text="Ficha cargada correctamente")
            self.root.after(0, _actualizar)
        threading.Thread(target=_cargar, daemon=True).start()

    def generar_automatico(self):
        if not self.ficha_actual:
            self.lbl_fb.config(text="Primero carga una ficha de Notion")
            return
        ficha = self.ficha_actual
        nombre = ficha.get("nombre_limpio", ficha.get("nombre", ""))
        estado = ficha.get("estado", "").upper()
        comentario = ficha.get("comentario", "")

        if "CONTACTAR" in estado:
            prompt = "Generá un primer mensaje de WhatsApp para contactar al cliente " + nombre + " de la Agencia Adri Rodrigo. Primer contacto, mensaje corto y profesional."
        elif "CONTENIDO" in estado:
            if not ficha.get("tiene_typeform"):
                prompt = "Generá un mensaje de WhatsApp para el cliente " + nombre + " pidiendole que complete el formulario Typeform de la Agencia Adri Rodrigo para conocer su proyecto."
            elif not ficha.get("tiene_drive"):
                prompt = "Generá un mensaje de WhatsApp para el cliente " + nombre + " recordandole que suba el contenido a su carpeta de Drive: logos, imagenes de productos y lista de productos en CSV."
            else:
                prompt = "Generá un mensaje de WhatsApp para hacer seguimiento al cliente " + nombre + " sobre el contenido que subio a Drive. " + ("Nota importante: " + comentario if comentario else "")
        else:
            prompt = "Generá un mensaje de seguimiento de WhatsApp para el cliente " + nombre + " de la Agencia Adri Rodrigo."

        self.lbl_fb.config(text="Generando...")
        self.root.update()
        def _g():
            r = llamar_claude(prompt)
            self.txt_msg.delete("1.0", "end")
            self.txt_msg.insert("1.0", r)
            self.lbl_fb.config(text="Listo. Copia y pega en WhatsApp.")
        threading.Thread(target=_g, daemon=True).start()

    def generar_mensaje_manual(self):
        if not self.ficha_actual:
            self.lbl_fb.config(text="Primero carga una ficha de Notion")
            return
        ficha = self.ficha_actual
        nombre = ficha.get("nombre_limpio", ficha.get("nombre", ""))
        tipo = self.tipo_var.get()
        prompts = {
            "primer_contacto": "Generá un primer mensaje de WhatsApp para contactar al cliente " + nombre + " de la Agencia Adri Rodrigo.",
            "envio_formulario": "Generá un mensaje de WhatsApp para enviarle el formulario Typeform al cliente " + nombre + " explicando el proceso.",
            "pedir_contenido": "Generá un mensaje de WhatsApp para pedirle el contenido al cliente " + nombre + ": logos, imagenes y lista de productos.",
            "seguimiento": "Generá un mensaje de seguimiento de WhatsApp para el cliente " + nombre + " preguntando como va con el contenido.",
        }
        prompt = prompts.get(tipo, prompts["primer_contacto"])
        self.lbl_fb.config(text="Generando...")
        self.root.update()
        def _g():
            r = llamar_claude(prompt)
            self.txt_msg.delete("1.0", "end")
            self.txt_msg.insert("1.0", r)
            self.lbl_fb.config(text="Listo.")
        threading.Thread(target=_g, daemon=True).start()

    def leer_typeform_pantalla(self):
        self.lbl_tf2.config(text="Cambia al Google Doc... (3 seg)", fg="#EF9F27")
        self.root.iconify()
        self.root.update()
        def _leer():
            import time
            time.sleep(3)
            screenshot = ImageGrab.grab()
            texto = pytesseract.image_to_string(screenshot, lang="spa+eng")
            self.root.after(0, lambda: [
                self.root.deiconify(),
                self.txt_tf.delete("1.0", "end"),
                self.txt_tf.insert("1.0", texto),
                self.lbl_tf2.config(text="Typeform leido correctamente", fg="#1D9E75")
            ])
        threading.Thread(target=_leer, daemon=True).start()

    def armar_resumen(self):
        datos = self.txt_tf.get("1.0", "end").strip()
        if not datos or datos == "Pega aqui los datos del Typeform o usa Leer pantalla...":
            return
        tipo = self.tipo_web.get()
        sistema = "Sos un asistente de una agencia de diseno web. Arma un Resumen Web estructurado para Notion con los datos del formulario del cliente. Se claro y conciso."
        prompt = ("Tipo de web: " + tipo + "\n\nDatos del formulario:\n" + datos[:4000] +
                 "\n\nArma el resumen con: NOMBRE DEL PROYECTO, TIPO DE WEB, RESPONSABLE, DESCRIPCION DEL NEGOCIO, OBJETIVO, PUBLICO OBJETIVO, REFERENTES, ESTRUCTURA DEL SITIO, COLORES, DOMINIO, REDES SOCIALES, OBSERVACIONES.")
        self.txt_res.delete("1.0", "end")
        self.txt_res.insert("1.0", "Generando resumen...")
        self.root.update()
        def _g():
            r = llamar_claude(prompt, sistema)
            self.txt_res.delete("1.0", "end")
            self.txt_res.insert("1.0", r)
            self.root.after(0, lambda: self.lbl_res_fb.config(text="Listo. Copia y pega en Notion."))
        threading.Thread(target=_g, daemon=True).start()

    def copiar_msg(self):
        t = self.txt_msg.get("1.0", "end").strip()
        if t:
            pyperclip.copy(t)
            self.lbl_fb.config(text="Copiado. Pega en WhatsApp con Ctrl+V")

    def copiar_res(self):
        t = self.txt_res.get("1.0", "end").strip()
        if t:
            pyperclip.copy(t)
            self.lbl_res_fb.config(text="Copiado al portapapeles")

    def guardar_hist(self):
        if self.ficha_actual:
            nombre = self.ficha_actual.get("nombre_limpio", "")
        else:
            nombre = "Cliente"
        msg = self.txt_msg.get("1.0", "end").strip()
        if msg:
            entrada = "[" + datetime.now().strftime("%d/%m %H:%M") + "] " + nombre + "\n" + msg + "\n" + "-"*40 + "\n"
            historial.append(entrada)
            self.txt_hist.config(state="normal")
            self.txt_hist.insert("1.0", entrada)
            self.txt_hist.config(state="disabled")
            self.lbl_fb.config(text="Guardado en historial")

    def limpiar_hist(self):
        historial.clear()
        self.txt_hist.config(state="normal")
        self.txt_hist.delete("1.0", "end")
        self.txt_hist.config(state="disabled")

    def guardar_cfg(self):
        global ANTHROPIC_API_KEY, NOTION_TOKEN_V2
        key = self.inp_claude_key.get()
        notion_key = self.inp_notion_key.get()
        if key and key != "sk-ant-...":
            ANTHROPIC_API_KEY = key
        if notion_key and notion_key != "v03:eyJ...":
            NOTION_TOKEN_V2 = notion_key
            init_notion()
        self.lbl_cfg.config(text="Configuracion guardada")

    def ejecutar(self):
        self.root.mainloop()

if __name__ == "__main__":
    app = AsistenteApp()
    app.ejecutar()
