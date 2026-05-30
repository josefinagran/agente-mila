import requests
import json
import sys
sys.path.insert(0, r'C:\asistente')

NOTION_HEADERS = None

def init_notion(token_v2):
    global NOTION_HEADERS
    NOTION_HEADERS = {
        "Cookie": "token_v2=" + token_v2,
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

def leer_ficha_cliente(url_ficha):
    page_id = extraer_id_de_url(url_ficha)
    
    r = requests.post("https://www.notion.so/api/v3/loadPageChunk",
        headers=NOTION_HEADERS,
        json={
            "pageId": page_id,
            "limit": 100,
            "chunkNumber": 0,
            "cursor": {"stack": []},
            "verticalColumns": False
        })
    
    if r.status_code != 200:
        return {"error": "Status " + str(r.status_code)}
    
    blocks = r.json().get("recordMap", {}).get("block", {})
    
    mejor_props = {}
    max_props = 0
    for bid, bdata in blocks.items():
        # Nivel correcto: value.value.properties
        v = bdata.get("value", {}).get("value", {})
        props = v.get("properties", {})
        if len(props) > max_props:
            max_props = len(props)
            mejor_props = props
    
    if not mejor_props:
        return {"error": "Sin propiedades", "bloques": len(blocks)}
    
    ficha = {
        "nombre": get_text(mejor_props.get("title", [])),
        "telefono": get_text(mejor_props.get("<onO", [])),
        "estado": get_text(mejor_props.get("'!~!", [])),
        "drive": get_link(mejor_props.get("D@Qo", [])),
        "typeform": get_link(mejor_props.get("DZtu", [])),
        "comentario": get_text(mejor_props.get("v^mX", [])),
        "url": url_ficha
    }
    
    return ficha

def analizar_ficha(ficha):
    resultado = {
        "nombre_limpio": "",
        "telefono": ficha.get("telefono", ""),
        "estado": ficha.get("estado", ""),
        "tiene_typeform": False,
        "tiene_drive": False,
        "typeform_url": ficha.get("typeform", ""),
        "drive_url": ficha.get("drive", ""),
        "comentario": ficha.get("comentario", ""),
        "siguiente_paso": ""
    }
    
    nombre = ficha.get("nombre", "")
    if nombre:
        partes = nombre.split(".")
        if len(partes) > 2:
            resultado["nombre_limpio"] = ".".join(partes[2:]).strip()
        else:
            resultado["nombre_limpio"] = nombre
    
    if ficha.get("typeform") and "http" in ficha.get("typeform", ""):
        resultado["tiene_typeform"] = True
    
    if ficha.get("drive") and "http" in ficha.get("drive", ""):
        resultado["tiene_drive"] = True
    
    estado = ficha.get("estado", "").upper()
    if "CONTACTAR" in estado:
        resultado["siguiente_paso"] = "primer_contacto"
    elif "CONTENIDO" in estado:
        if not resultado["tiene_typeform"]:
            resultado["siguiente_paso"] = "enviar_formulario"
        elif not resultado["tiene_drive"]:
            resultado["siguiente_paso"] = "pedir_contenido"
        else:
            resultado["siguiente_paso"] = "revisar_contenido"
    elif "ASIGNAR" in estado:
        resultado["siguiente_paso"] = "listo_para_asignar"
    else:
        resultado["siguiente_paso"] = "revisar_manualmente"
    
    return resultado

def leer_base_datos(url_base):
    """Lee todos los clientes de la base de datos principal"""
    page_id = extraer_id_de_url(url_base)
    
    r = requests.post("https://www.notion.so/api/v3/loadPageChunk",
        headers=NOTION_HEADERS,
        json={
            "pageId": page_id,
            "limit": 200,
            "chunkNumber": 0,
            "cursor": {"stack": []},
            "verticalColumns": False
        })
    
    if r.status_code != 200:
        return []
    
    blocks = r.json().get("recordMap", {}).get("block", {})
    clientes = []
    
    for bid, bdata in blocks.items():
        v = bdata.get("value", {}).get("value", {})
        props = v.get("properties", {})
        if not props:
            continue
        
        estado = get_text(props.get("'!~!", []))
        nombre = get_text(props.get("title", []))
        
        if nombre and estado:
            clientes.append({
                "nombre": nombre,
                "estado": estado,
                "telefono": get_text(props.get("<onO", [])),
                "drive": get_link(props.get("D@Qo", [])),
                "typeform": get_link(props.get("DZtu", [])),
                "comentario": get_text(props.get("v^mX", [])),
                "id": bid
            })
    
    return clientes

if __name__ == "__main__":
    from config import NOTION_TOKEN_V2
    init_notion(NOTION_TOKEN_V2)
    
    url = "https://www.notion.so/adrirodrigoagencia/3-14317-Pilar-P-rez-Autonomo-Consultor-a-y-asesor-a-SIN-IVA-2ed26541cafd8030b1f1d41d72872db0"
    
    print("Leyendo ficha...")
    ficha = leer_ficha_cliente(url)
    print("\nDatos:")
    for k, v in ficha.items():
        print("  " + k + ": " + str(v))
    
    print("\nAnalisis:")
    analisis = analizar_ficha(ficha)
    for k, v in analisis.items():
        print("  " + k + ": " + str(v))
