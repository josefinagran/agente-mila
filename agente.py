import requests
import json
import os
import sys
from datetime import datetime, timedelta
import anthropic
import tkinter as tk
from tkinter import ttk, scrolledtext
import threading
import pyperclip

sys.path.insert(0, r'C:\asistente')
from config import NOTION_TOKEN_V2, ANTHROPIC_API_KEY

# Configuracion
COLLECTION_ID = "7cf5eb96-ed0e-4043-8de2-9c11c9a2f009"
SPACE_ID = "34fd5b48-069d-4a92-a4ec-98ee0fb5747b"
VIEW_ID = "11212fe5-c936-4441-80a2-04070e93ef18"
REGISTRO_FILE = r"C:\asistente\registro_contactos.json"
ESTADOS_ACTIVOS = ["PEND. CONTENIDO", "JUST + PEND CONTENIDO"]
DIAS_ENTRE_CONTACTOS = 7

HEADERS = {
    "Cookie": "token_v2=" + NOTION_TOKEN_V2,
    "Content-Type": "application/json",
    "notion-client-version": "23.13.20260404.1601"
}

def cargar_registro():
    if os.path.exists(REGISTRO_FILE):
        with open(REGISTRO_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}

def guardar_registro(registro):
    with open(REGISTRO_FILE, "w", encoding="utf-8") as f:
        json.dump(registro, f, ensure_ascii=False, indent=2)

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

def obtener_todos_ids():
    """Obtiene todos los IDs de bloques de la coleccion paginando"""
    todos_ids = []
    cursor = None
    
    while True:
        body = {
            "collection": {"id": COLLECTION_ID, "spaceId": SPACE_ID},
            "collectionView": {"id": VIEW_ID, "spaceId": SPACE_ID},
            "query2": {},
            "loader": {
                "type": "reducer",
                "reducers": {"collection_group_results": {"type": "results", "limit": 500}},
                "searchQuery": "",
                "userTimeZone": "America/Argentina/Buenos_Aires"
            }
        }
        if cursor:
            body["loader"]["cursor"] = cursor
            
        r = requests.post("https://www.notion.so/api/v3/queryCollection",
                         headers=HEADERS, json=body)
        if r.status_code != 200:
            break
            
        data = r.json()
        result = data.get("result", {})
        reducers = result.get("reducerResults", {})
        group = reducers.get("collection_group_results", {})
        ids = group.get("blockIds", [])
        
        for bid in ids:
            if bid not in todos_ids:
                todos_ids.append(bid)
        
        has_more = group.get("hasMore", False)
        if not has_more or not ids:
            break
            
        # Intentar obtener cursor para siguiente pagina
        cursor = group.get("cursor")
        if not cursor:
            break
    
    return todos_ids

def leer_bloques_batch(block_ids):
    """Lee propiedades de multiples bloques en una sola llamada"""
    if not block_ids:
        return {}
    
    r = requests.post("https://www.notion.so/api/v3/syncRecordValues",
        headers=HEADERS,
        json={
            "requests": [
                {"pointer": {"table": "block", "id": bid}, "version": -1}
                for bid in block_ids
            ]
        })
    
    if r.status_code != 200:
        return {}
    
    return r.json().get("recordMap", {}).get("block", {})

def obtener_clientes_activos():
    """Obtiene todos los clientes en estados activos"""
    print("Obteniendo IDs de la coleccion...")
    todos_ids = obtener_todos_ids()
    print(f"Total IDs: {len(todos_ids)}")
    
    clientes = []
    
    # Procesar en grupos de 50
    for i in range(0, len(todos_ids), 50):
        grupo = todos_ids[i:i+50]
        blocks = leer_bloques_batch(grupo)
        
        for bid, bdata in blocks.items():
            v = bdata.get("value", {}).get("value", {})
            props = v.get("properties", {})
            if not props:
                continue
            try:
                nombre = get_text(props.get("title", []))
                estado = get_text(props.get("'!~!", []))
                
                if not nombre or not estado:
                    continue
                    
                if any(e in estado.upper() for e in ["PEND. CONTENIDO", "JUST + PEND CONTENIDO"]):
                    tel = get_text(props.get("<onO", []))
                    drive = get_link(props.get("D@Qo", []))
                    typeform = get_link(props.get("DZtu", []))
                    comentario = get_text(props.get("v^mX", []))
                    
                    nombre_limpio = nombre
                    partes = nombre.split(".")
                    if len(partes) > 2:
                        nombre_limpio = ".".join(partes[2:]).strip()
                    
                    clientes.append({
                        "id": bid,
                        "nombre": nombre_limpio,
                        "nombre_completo": nombre,
                        "estado": estado,
                        "telefono": tel,
                        "drive": drive,
                        "typeform": typeform,
                        "comentario": comentario,
                        "tiene_typeform": bool(typeform and "http" in typeform),
                        "tiene_drive": bool(drive and "http" in drive)
                    })
            except:
                pass
        
        print(f"Procesados {min(i+50, len(todos_ids))}/{len(todos_ids)}...")
    
    return clientes

def analizar_agenda(clientes, registro):
    """Determina a quienes contactar hoy"""
    hoy = datetime.now()
    agenda_hoy = []
    sin_contactar = []
    contactados_reciente = []
    
    for c in clientes:
        cid = c["id"]
        ultimo = registro.get(cid, {}).get("ultimo_contacto")
        
        if not ultimo:
            # Nunca contactado
            sin_contactar.append(c)
        else:
            fecha_ultimo = datetime.fromisoformat(ultimo)
            dias_desde = (hoy - fecha_ultimo).days
            
            if dias_desde >= DIAS_ENTRE_CONTACTOS:
                c["dias_desde_contacto"] = dias_desde
                agenda_hoy.append(c)
            else:
                c["dias_desde_contacto"] = dias_desde
                c["dias_para_contactar"] = DIAS_ENTRE_CONTACTOS - dias_desde
                contactados_reciente.append(c)
    
    return agenda_hoy, sin_contactar, contactados_reciente

def generar_plan_con_claude(agenda_hoy, sin_contactar, clientes_total):
    """Usa Claude para generar un plan inteligente del dia"""
    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    
    resumen_agenda = []
    for c in agenda_hoy[:10]:
        dias = c.get("dias_desde_contacto", "?")
        tf = "con TF" if c["tiene_typeform"] else "sin TF"
        drv = "con Drive" if c["tiene_drive"] else "sin Drive"
        nota = c.get("comentario", "")[:80] if c.get("comentario") else ""
        resumen_agenda.append(f"- {c['nombre']} ({dias} dias, {tf}, {drv}) {nota}")
    
    resumen_nuevos = []
    for c in sin_contactar[:5]:
        tf = "con TF" if c["tiene_typeform"] else "sin TF"
        resumen_nuevos.append(f"- {c['nombre']} ({tf})")
    
    prompt = f"""Sos el asistente de Josefina de la Agencia Adri Rodrigo. Hoy es {hoy_str()}.

CLIENTES A CONTACTAR HOY (llevan 7+ dias sin contacto):
{chr(10).join(resumen_agenda) if resumen_agenda else "Ninguno por ahora"}

CLIENTES NUEVOS SIN PRIMER CONTACTO:
{chr(10).join(resumen_nuevos) if resumen_nuevos else "Ninguno"}

TOTAL CLIENTES ACTIVOS: {clientes_total}

Genera un resumen ejecutivo para Josefina con:
1. Cuantos clientes tocan hoy y cuales son prioridad
2. Recomendaciones especificas para cada uno segun su estado
3. Orden sugerido para abordarlos

Usa tono directo y practico. Maximo 200 palabras."""

    respuesta = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=400,
        messages=[{"role": "user", "content": prompt}]
    )
    return respuesta.content[0].text

def hoy_str():
    return datetime.now().strftime("%d/%m/%Y")

def generar_mensaje_cliente(cliente):
    """Genera el mensaje de WhatsApp para un cliente especifico"""
    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    
    nombre = cliente["nombre"]
    tiene_tf = cliente["tiene_typeform"]
    tiene_drv = cliente["tiene_drive"]
    comentario = cliente.get("comentario", "")
    dias = cliente.get("dias_desde_contacto", 0)
    
    if not tiene_tf:
        situacion = "todavia no completo el formulario Typeform"
        accion = "recordarle que complete el formulario para avanzar con su web"
    elif not tiene_drv:
        situacion = "completo el formulario pero todavia no subio el contenido al Drive"
        accion = "pedirle que suba logos, imagenes y lista de productos al Drive"
    else:
        situacion = "ya subio contenido al Drive"
        accion = "revisar que este todo completo o dar el siguiente paso"
    
    nota_extra = f"Nota importante: {comentario}" if comentario else ""
    
    prompt = f"""Genera un mensaje de WhatsApp para el cliente {nombre} de la Agencia Adri Rodrigo.

SITUACION: {situacion}
OBJETIVO: {accion}
DIAS SIN CONTACTO: {dias}
{nota_extra}

ESTILO EXACTO DE JOSEFINA:
- Saludo: "Hola [nombre] que tal?" (sin signo de apertura)
- Tono informal pero profesional
- Mensajes cortos y directos
- Nunca presionar, siempre amable
- Mencionar que es de la agencia si hace tiempo que no hablan
- Usar "te" no "le"

Responde SOLO con el mensaje, sin explicaciones."""

    respuesta = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=300,
        messages=[{"role": "user", "content": prompt}]
    )
    return respuesta.content[0].text

class AgenteApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Agente Diario - Adri Rodrigo")
        self.root.geometry("600x800")
        self.root.configure(bg="#1a1a1a")
        self.registro = cargar_registro()
        self.clientes_agenda = []
        self.clientes_nuevos = []
        self.cliente_actual = None
        self.construir_ui()

    def construir_ui(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TNotebook", background="#1a1a1a", borderwidth=0)
        style.configure("TNotebook.Tab", background="#2a2a2a", foreground="#aaaaaa", padding=[12, 6])
        style.map("TNotebook.Tab", background=[("selected", "#3a3a3a")], foreground=[("selected", "#ffffff")])

        nb = ttk.Notebook(self.root)
        nb.pack(fill="both", expand=True, padx=10, pady=10)

        self.t1 = tk.Frame(nb, bg="#1a1a1a")
        self.t2 = tk.Frame(nb, bg="#1a1a1a")
        nb.add(self.t1, text="  Agenda del dia  ")
        nb.add(self.t2, text="  Generar mensaje  ")

        self.tab_agenda()
        self.tab_mensaje()

    def lbl(self, p, t, c="#aaaaaa", b=False, size=11):
        return tk.Label(p, text=t, bg="#1a1a1a", fg=c,
                       font=("Segoe UI", size, "bold" if b else "normal"))

    def btn(self, p, t, cmd, bg="#1D9E75", fg="#ffffff"):
        return tk.Button(p, text=t, command=cmd, bg=bg, fg=fg, relief="flat",
                        font=("Segoe UI", 11), cursor="hand2", padx=10, pady=8,
                        bd=0, activebackground=bg, activeforeground=fg)

    def tab_agenda(self):
        f = self.t1

        self.lbl(f, "Agente Diario", c="#ffffff", b=True, size=14).pack(padx=14, pady=(14,4), anchor="w")
        self.lbl(f, "Revisa Notion y te dice a quien contactar hoy", c="#666666").pack(padx=14, anchor="w")

        self.btn(f, "Analizar Notion ahora", self.analizar_notion).pack(fill="x", padx=14, pady=(12,4))

        self.lbl_estado_analisis = self.lbl(f, "", c="#EF9F27")
        self.lbl_estado_analisis.pack(anchor="w", padx=14)

        tk.Frame(f, bg="#2a2a2a", height=1).pack(fill="x", padx=14, pady=8)

        self.lbl(f, "Plan del dia (generado por IA)", c="#ffffff", b=True).pack(anchor="w", padx=14, pady=(4,2))
        self.txt_plan = tk.Text(f, height=8, bg="#111111", fg="#cccccc",
                               relief="flat", font=("Segoe UI", 10), bd=6, wrap="word", state="disabled")
        self.txt_plan.pack(fill="x", padx=14, pady=2)

        tk.Frame(f, bg="#2a2a2a", height=1).pack(fill="x", padx=14, pady=8)

        self.lbl(f, "Clientes para hoy", c="#ffffff", b=True).pack(anchor="w", padx=14, pady=(4,2))

        fr_lista = tk.Frame(f, bg="#1a1a1a")
        fr_lista.pack(fill="both", expand=True, padx=14, pady=2)

        self.lista_clientes = tk.Listbox(fr_lista, bg="#2a2a2a", fg="#ffffff",
                                          relief="flat", font=("Segoe UI", 11),
                                          selectbackground="#534AB7", bd=6,
                                          activestyle="none")
        self.lista_clientes.pack(fill="both", expand=True)
        self.lista_clientes.bind("<<ListboxSelect>>", self.seleccionar_cliente)

    def tab_mensaje(self):
        f = self.t2

        self.lbl_cliente_sel = self.lbl(f, "Selecciona un cliente de la agenda", c="#666666", size=12)
        self.lbl_cliente_sel.pack(padx=14, pady=(14,4), anchor="w")

        self.lbl_datos = tk.Label(f, text="", bg="#1a1a1a", fg="#aaaaaa",
                                   font=("Segoe UI", 10), justify="left")
        self.lbl_datos.pack(anchor="w", padx=14)

        tk.Frame(f, bg="#2a2a2a", height=1).pack(fill="x", padx=14, pady=8)

        self.btn(f, "Generar mensaje con IA", self.generar_mensaje_actual).pack(fill="x", padx=14, pady=(4,4))

        self.lbl(f, "Mensaje generado", c="#ffffff", b=True).pack(anchor="w", padx=14, pady=(8,2))
        self.txt_msg = tk.Text(f, height=8, bg="#2a2a2a", fg="#ffffff",
                               relief="flat", font=("Segoe UI", 11), bd=6, wrap="word")
        self.txt_msg.pack(fill="x", padx=14, pady=2)

        fr = tk.Frame(f, bg="#1a1a1a")
        fr.pack(fill="x", padx=14, pady=6)
        self.btn(fr, "Copiar", self.copiar_msg, bg="#2a2a2a").pack(side="left", padx=(0,6))
        self.btn(fr, "Marcar como contactado", self.marcar_contactado, bg="#1D9E75").pack(side="left")

        self.lbl_msg_fb = self.lbl(f, "", c="#1D9E75")
        self.lbl_msg_fb.pack(anchor="w", padx=14, pady=4)

        self.lbl(f, "Notas del cliente", c="#ffffff", b=True).pack(anchor="w", padx=14, pady=(8,2))
        self.lbl_notas = tk.Label(f, text="", bg="#111111", fg="#888888",
                                   font=("Segoe UI", 10), wraplength=520,
                                   justify="left", padx=10, pady=8)
        self.lbl_notas.pack(fill="x", padx=14)

    def analizar_notion(self):
        self.lbl_estado_analisis.config(text="Conectando con Notion...")
        self.root.update()

        def _analizar():
            try:
                clientes = obtener_clientes_activos()
                agenda, nuevos, recientes = analizar_agenda(clientes, self.registro)

                self.clientes_agenda = agenda + nuevos
                self.clientes_nuevos = nuevos

                self.root.after(0, lambda: self.lbl_estado_analisis.config(
                    text=f"Listo: {len(agenda)} para hoy, {len(nuevos)} nuevos, {len(recientes)} contactados esta semana"))

                # Generar plan con Claude
                if clientes:
                    plan = generar_plan_con_claude(agenda, nuevos, len(clientes))
                    self.root.after(0, lambda: self._mostrar_plan(plan))

                # Llenar lista
                self.root.after(0, lambda: self._llenar_lista(agenda, nuevos))

            except Exception as e:
                self.root.after(0, lambda: self.lbl_estado_analisis.config(
                    text="Error: " + str(e)[:80]))

        threading.Thread(target=_analizar, daemon=True).start()

    def _mostrar_plan(self, plan):
        self.txt_plan.config(state="normal")
        self.txt_plan.delete("1.0", "end")
        self.txt_plan.insert("1.0", plan)
        self.txt_plan.config(state="disabled")

    def _llenar_lista(self, agenda, nuevos):
        self.lista_clientes.delete(0, "end")
        for c in nuevos:
            self.lista_clientes.insert("end", "🆕 " + c["nombre"][:50])
        for c in agenda:
            dias = c.get("dias_desde_contacto", "?")
            self.lista_clientes.insert("end", f"📅 {dias}d | " + c["nombre"][:45])

    def seleccionar_cliente(self, event):
        sel = self.lista_clientes.curselection()
        if not sel:
            return
        idx = sel[0]
        if idx < len(self.clientes_nuevos):
            self.cliente_actual = self.clientes_nuevos[idx]
        else:
            self.cliente_actual = self.clientes_agenda[idx - len(self.clientes_nuevos) + len(self.clientes_nuevos)]
            # Corregir indice
            agenda_idx = idx - len(self.clientes_nuevos)
            agenda_sin_nuevos = [c for c in self.clientes_agenda if c not in self.clientes_nuevos]
            if 0 <= agenda_idx < len(agenda_sin_nuevos):
                self.cliente_actual = agenda_sin_nuevos[agenda_idx]
            else:
                self.cliente_actual = self.clientes_nuevos[idx] if idx < len(self.clientes_nuevos) else None

        if self.cliente_actual:
            c = self.cliente_actual
            self.lbl_cliente_sel.config(text=c["nombre"], fg="#ffffff")
            tf = "Si" if c["tiene_typeform"] else "No"
            drv = "Si" if c["tiene_drive"] else "No"
            self.lbl_datos.config(text=f"Tel: {c['telefono']}  |  Typeform: {tf}  |  Drive: {drv}  |  Estado: {c['estado']}")
            nota = c.get("comentario", "Sin notas")
            self.lbl_notas.config(text=nota if nota else "Sin notas")
            self.txt_msg.delete("1.0", "end")
            self.lbl_msg_fb.config(text="")

    def generar_mensaje_actual(self):
        if not self.cliente_actual:
            self.lbl_msg_fb.config(text="Selecciona un cliente primero")
            return
        self.lbl_msg_fb.config(text="Generando...")
        self.root.update()
        def _g():
            msg = generar_mensaje_cliente(self.cliente_actual)
            self.root.after(0, lambda: [
                self.txt_msg.delete("1.0", "end"),
                self.txt_msg.insert("1.0", msg),
                self.lbl_msg_fb.config(text="Listo. Edita si queres y copia.")
            ])
        threading.Thread(target=_g, daemon=True).start()

    def copiar_msg(self):
        t = self.txt_msg.get("1.0", "end").strip()
        if t:
            pyperclip.copy(t)
            self.lbl_msg_fb.config(text="Copiado. Pega en WhatsApp con Ctrl+V")

    def marcar_contactado(self):
        if not self.cliente_actual:
            return
        cid = self.cliente_actual["id"]
        self.registro[cid] = {
            "ultimo_contacto": datetime.now().isoformat(),
            "nombre": self.cliente_actual["nombre"]
        }
        guardar_registro(self.registro)
        self.lbl_msg_fb.config(text="Marcado como contactado hoy")
        # Remover de la lista
        sel = self.lista_clientes.curselection()
        if sel:
            self.lista_clientes.delete(sel[0])

    def ejecutar(self):
        self.root.mainloop()

if __name__ == "__main__":
    app = AgenteApp()
    app.ejecutar()
