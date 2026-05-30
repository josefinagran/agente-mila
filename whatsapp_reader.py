"""
whatsapp_reader.py
Conecta con el Firefox ya abierto (perfil de trabajo con WhatsApp Web)
y lee la conversacion de un cliente buscandolo por telefono.

Requiere que Firefox este corriendo con remote debugging activo.
Ver instrucciones en iniciar_firefox_debug.bat
"""

import time
import re
import json
import os
from datetime import datetime

# ─── Selenium ────────────────────────────────────────────────────────────────
from selenium import webdriver
from selenium.webdriver.firefox.options import Options
from selenium.webdriver.firefox.firefox_profile import FirefoxProfile
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException, NoSuchElementException, WebDriverException
)

# ─── Constantes ──────────────────────────────────────────────────────────────
MARIONETTE_PORT   = 2828          # Puerto por defecto de Firefox Marionette
WHATSAPP_URL      = "https://web.whatsapp.com"
ESPERA_CARGA      = 15            # segundos max para que cargue WhatsApp
ESPERA_BUSQUEDA   = 8             # segundos max para encontrar contacto
MENSAJES_A_LEER   = 30            # cuantos mensajes recientes leer
CACHE_FILE        = r"C:\asistente\wa_cache.json"   # cache de conversaciones

# ─── Cache local ─────────────────────────────────────────────────────────────

def cargar_cache():
    if os.path.exists(CACHE_FILE):
        try:
            with open(CACHE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except:
            pass
    return {}

def guardar_cache(cache):
    try:
        with open(CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(cache, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"[WA] Error guardando cache: {e}")

# ─── Normalizar telefono ──────────────────────────────────────────────────────

def normalizar_telefono(raw: str) -> list[str]:
    """
    Extrae todos los numeros del campo telefono de Notion.
    Ejemplos de entrada:
      "695520224 - +34699920034 (Angel)"
      "612345678"
      "+34 612 345 678"
    Devuelve lista de strings solo con digitos, sin el 0034 ni +34 iniciales.
    """
    # Separar por guion, coma o punto y coma
    partes = re.split(r"[-,;]", raw)
    numeros = []
    for p in partes:
        # Quitar texto entre parentesis y espacios
        p = re.sub(r"\(.*?\)", "", p).strip()
        # Extraer solo digitos
        digitos = re.sub(r"\D", "", p)
        if not digitos:
            continue
        # Quitar prefijo pais 0034 o 34 si tiene 11+ digitos
        if len(digitos) >= 11 and digitos.startswith("34"):
            digitos = digitos[2:]
        elif len(digitos) >= 12 and digitos.startswith("0034"):
            digitos = digitos[4:]
        if len(digitos) >= 7:
            numeros.append(digitos)
    return numeros


# ─── Conexion con Firefox ─────────────────────────────────────────────────────

_driver = None   # instancia global reutilizable

def conectar_firefox() -> webdriver.Firefox | None:
    """
    Se conecta al Firefox ya abierto via Marionette.
    Retorna el driver o None si falla.
    """
    global _driver
    if _driver:
        try:
            _ = _driver.current_url   # test rapido
            return _driver
        except:
            _driver = None

    opts = Options()
    opts.add_argument("--marionette-port")
    opts.add_argument(str(MARIONETTE_PORT))
    opts.add_argument("--connect-existing")

    try:
        _driver = webdriver.Firefox(options=opts)
        print("[WA] Conectado a Firefox existente.")
        return _driver
    except WebDriverException as e:
        print(f"[WA] No se pudo conectar a Firefox: {e}")
        print("[WA] Asegurate de correr iniciar_firefox_debug.bat primero.")
        return None


def ir_a_whatsapp(driver) -> bool:
    """Navega a WhatsApp Web si no esta ya ahi. Retorna True si ok."""
    try:
        url_actual = driver.current_url
        if WHATSAPP_URL in url_actual:
            return True
        # Buscar pestana de WhatsApp entre las abiertas
        handles_originales = driver.current_window_handle
        for handle in driver.window_handles:
            driver.switch_to.window(handle)
            if WHATSAPP_URL in driver.current_url:
                print("[WA] Pestana de WhatsApp encontrada.")
                return True
        # No estaba abierta, abrir nueva
        driver.switch_to.window(handles_originales)
        driver.get(WHATSAPP_URL)
        time.sleep(3)
        return True
    except Exception as e:
        print(f"[WA] Error navegando a WhatsApp: {e}")
        return False


# ─── Buscar contacto por telefono ─────────────────────────────────────────────

def buscar_contacto_por_telefono(driver, telefono_raw: str) -> bool:
    """
    Busca un contacto en WhatsApp Web por numero de telefono.
    Retorna True si encontro y abrio la conversacion.
    """
    numeros = normalizar_telefono(telefono_raw)
    if not numeros:
        print(f"[WA] No se pudo extraer numero de: {telefono_raw}")
        return False

    print(f"[WA] Buscando numeros: {numeros}")

    for numero in numeros:
        try:
            # Metodo 1: URL directa wa.me (mas confiable)
            url_directa = f"https://web.whatsapp.com/send?phone={numero}"
            driver.get(url_directa)
            time.sleep(4)

            # Esperar que aparezca el chat o error
            wait = WebDriverWait(driver, ESPERA_BUSQUEDA)
            try:
                # Si aparece el campo de texto = conversacion abierta
                wait.until(EC.presence_of_element_located(
                    (By.CSS_SELECTOR, "div[data-tab='10']")   # caja de texto WA
                ))
                print(f"[WA] Conversacion abierta con {numero}")
                return True
            except TimeoutException:
                # Puede haber un dialogo de error "numero no encontrado"
                try:
                    boton_ok = driver.find_element(By.CSS_SELECTOR, "div[role='button']")
                    if boton_ok:
                        boton_ok.click()
                except:
                    pass
                print(f"[WA] Numero {numero} no encontrado en WA, probando siguiente...")
                continue

        except Exception as e:
            print(f"[WA] Error buscando {numero}: {e}")
            continue

    # Metodo 2: Buscar por nombre en la barra de busqueda
    print("[WA] Intentando busqueda por barra de WhatsApp...")
    try:
        driver.get(WHATSAPP_URL)
        time.sleep(3)
        wait = WebDriverWait(driver, ESPERA_CARGA)

        # Clic en el icono de busqueda
        barra = wait.until(EC.element_to_be_clickable(
            (By.CSS_SELECTOR, "span[data-icon='search']")
        ))
        barra.click()
        time.sleep(0.5)

        # Escribir el primer numero
        campo = wait.until(EC.presence_of_element_located(
            (By.CSS_SELECTOR, "div[contenteditable='true'][data-tab='3']")
        ))
        campo.send_keys(numeros[0])
        time.sleep(2)

        # Tomar el primer resultado
        resultados = driver.find_elements(By.CSS_SELECTOR, "div[role='listitem']")
        if resultados:
            resultados[0].click()
            time.sleep(1)
            print("[WA] Contacto encontrado via busqueda.")
            return True
    except Exception as e:
        print(f"[WA] Error en busqueda alternativa: {e}")

    return False


# ─── Leer mensajes ────────────────────────────────────────────────────────────

def leer_mensajes_conversacion(driver, limite: int = MENSAJES_A_LEER) -> list[dict]:
    """
    Lee los ultimos mensajes de la conversacion abierta.
    Retorna lista de dicts: {"tipo": "enviado"|"recibido", "texto": str, "hora": str}
    """
    mensajes = []
    try:
        wait = WebDriverWait(driver, 10)

        # Esperar que aparezcan mensajes
        wait.until(EC.presence_of_element_located(
            (By.CSS_SELECTOR, "div.message-in, div.message-out")
        ))

        # Buscar todos los mensajes visibles
        msgs_out = driver.find_elements(By.CSS_SELECTOR, "div.message-out")  # enviados por Josefina
        msgs_in  = driver.find_elements(By.CSS_SELECTOR, "div.message-in")   # recibidos del cliente

        # Combinar y ordenar por posicion en el DOM
        todos = []
        for m in msgs_out:
            todos.append(("enviado", m))
        for m in msgs_in:
            todos.append(("recibido", m))

        # Ordenar por posicion vertical aproximada
        try:
            todos.sort(key=lambda x: x[1].location.get("y", 0))
        except:
            pass

        # Tomar los ultimos N
        todos = todos[-limite:]

        for tipo, elem in todos:
            try:
                # Extraer texto
                try:
                    texto_elem = elem.find_element(By.CSS_SELECTOR, "span.selectable-text")
                    texto = texto_elem.text.strip()
                except:
                    try:
                        texto = elem.find_element(
                            By.CSS_SELECTOR, "div[class*='copyable-text']"
                        ).get_attribute("data-pre-plain-text") or ""
                        # Limpiar prefijo "[hora] Nombre: "
                        texto = re.sub(r"^\[.*?\]\s*.*?:\s*", "", texto).strip()
                    except:
                        texto = ""

                if not texto:
                    continue

                # Extraer hora
                hora = ""
                try:
                    meta = elem.find_element(By.CSS_SELECTOR, "div[data-pre-plain-text]")
                    raw = meta.get_attribute("data-pre-plain-text") or ""
                    match = re.search(r"\[(\d{1,2}:\d{2})", raw)
                    if match:
                        hora = match.group(1)
                except:
                    pass

                mensajes.append({"tipo": tipo, "texto": texto, "hora": hora})
            except:
                continue

    except TimeoutException:
        print("[WA] No se encontraron mensajes en la conversacion.")
    except Exception as e:
        print(f"[WA] Error leyendo mensajes: {e}")

    return mensajes


def formatear_conversacion(mensajes: list[dict]) -> str:
    """
    Convierte la lista de mensajes en texto legible para pasarle a Claude.
    """
    if not mensajes:
        return "Sin mensajes previos."
    lineas = []
    for m in mensajes:
        hora = f"[{m['hora']}] " if m["hora"] else ""
        quien = "Josefina" if m["tipo"] == "enviado" else "Cliente"
        lineas.append(f"{hora}{quien}: {m['texto']}")
    return "\n".join(lineas)


# ─── Funcion principal exportable ─────────────────────────────────────────────

def obtener_conversacion(telefono_raw: str, usar_cache: bool = True) -> dict:
    """
    Funcion principal. Dado un telefono de Notion:
    1. Revisa cache local
    2. Si no hay cache reciente, abre WhatsApp y lee la conversacion
    3. Guarda en cache y retorna resultado

    Retorna dict:
    {
        "ok": bool,
        "telefono": str,
        "mensajes": list[dict],
        "conversacion_texto": str,
        "ultimo_mensaje_cliente": str,
        "timestamp": str,
        "desde_cache": bool,
        "error": str | None
    }
    """
    cache = cargar_cache()
    numeros = normalizar_telefono(telefono_raw)
    clave = numeros[0] if numeros else telefono_raw

    # Revisar cache (valido por 2 horas)
    if usar_cache and clave in cache:
        entrada = cache[clave]
        ts = datetime.fromisoformat(entrada.get("timestamp", "2000-01-01"))
        edad_min = (datetime.now() - ts).total_seconds() / 60
        if edad_min < 120:
            print(f"[WA] Usando cache para {clave} (hace {int(edad_min)} min)")
            entrada["desde_cache"] = True
            return entrada

    resultado = {
        "ok": False,
        "telefono": clave,
        "mensajes": [],
        "conversacion_texto": "",
        "ultimo_mensaje_cliente": "",
        "timestamp": datetime.now().isoformat(),
        "desde_cache": False,
        "error": None
    }

    driver = conectar_firefox()
    if not driver:
        resultado["error"] = "No se pudo conectar a Firefox. Correr iniciar_firefox_debug.bat"
        return resultado

    if not ir_a_whatsapp(driver):
        resultado["error"] = "No se pudo navegar a WhatsApp Web"
        return resultado

    if not buscar_contacto_por_telefono(driver, telefono_raw):
        resultado["error"] = f"Contacto no encontrado para: {telefono_raw}"
        return resultado

    time.sleep(2)
    mensajes = leer_mensajes_conversacion(driver)

    resultado["ok"] = True
    resultado["mensajes"] = mensajes
    resultado["conversacion_texto"] = formatear_conversacion(mensajes)

    # Ultimo mensaje del cliente
    for m in reversed(mensajes):
        if m["tipo"] == "recibido":
            resultado["ultimo_mensaje_cliente"] = m["texto"]
            break

    # Guardar en cache
    cache[clave] = resultado
    guardar_cache(cache)

    return resultado


# ─── Test rapido ──────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=== Test whatsapp_reader.py ===")
    print("Asegurate de tener Firefox abierto con el perfil de trabajo.")
    print()

    # Usar un numero de prueba (cambiar por uno real de Notion)
    telefono_prueba = input("Ingresa el telefono del cliente (como aparece en Notion): ").strip()

    if telefono_prueba:
        resultado = obtener_conversacion(telefono_prueba, usar_cache=False)
        print()
        print(f"OK: {resultado['ok']}")
        if resultado['error']:
            print(f"Error: {resultado['error']}")
        else:
            print(f"Mensajes leidos: {len(resultado['mensajes'])}")
            print(f"Ultimo mensaje cliente: {resultado['ultimo_mensaje_cliente'][:100]}")
            print()
            print("--- Conversacion ---")
            print(resultado["conversacion_texto"][-2000:])   # ultimos 2000 chars
