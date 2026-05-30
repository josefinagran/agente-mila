from selenium import webdriver
from selenium.webdriver.firefox.options import Options
from selenium.webdriver.firefox.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.firefox import GeckoDriverManager
import time
import re

# URLs de trabajo
URL_NOTION_BASE = "https://www.notion.so"
URL_DRIVE_CLIENTES = "https://drive.google.com/drive/folders/1Z21R0gtabKiFf74UkfBvMNAxN0gnY8nU"

driver = None

def iniciar_navegador():
    global driver
    try:
        opciones = Options()
        opciones.debugger_address = "localhost:2828"
        servicio = Service(GeckoDriverManager().install())
        driver = webdriver.Firefox(service=servicio, options=opciones)
        driver.set_page_load_timeout(30)
        print("Conectado al Firefox de Trabajo")
        return True
    except Exception as e:
        print("Error conectando: " + str(e))
        return False

def cerrar_navegador():
    global driver
    if driver:
        driver.quit()
        driver = None

def leer_notion_ficha(url_ficha):
    """
    Lee una ficha de Notion y extrae los campos clave.
    Retorna dict con typeform, drive, estado, comentarios
    """
    global driver
    if not driver:
        if not iniciar_navegador():
            return None
    try:
        driver.get(url_ficha)
        time.sleep(4)
        
        texto_completo = driver.find_element(By.TAG_NAME, "body").text
        
        resultado = {
            "typeform": "",
            "drive": "",
            "estado": "",
            "nombre": "",
            "texto_completo": texto_completo[:3000]
        }
        
        lineas = texto_completo.split("\n")
        for i, linea in enumerate(lineas):
            linea_lower = linea.lower()
            if "typeform" in linea_lower:
                if i + 1 < len(lineas):
                    resultado["typeform"] = lineas[i + 1].strip()
                else:
                    resultado["typeform"] = linea.replace("TypeForm", "").replace("typeform", "").strip()
            if "drive" in linea_lower and "google" in lineas[i + 1 if i + 1 < len(lineas) else i].lower():
                resultado["drive"] = lineas[i + 1].strip() if i + 1 < len(lineas) else ""
            if "pend." in linea_lower or "pendiente" in linea_lower:
                resultado["estado"] = linea.strip()

        urls = re.findall(r'https?://[^\s]+', texto_completo)
        for url in urls:
            if "drive.google.com" in url:
                resultado["drive"] = url
            if "docs.google.com" in url or "adrirodrigo.es" in url:
                resultado["typeform"] = url

        return resultado
        
    except Exception as e:
        return {"error": str(e), "texto_completo": ""}

def leer_drive_carpeta(url_carpeta):
    """
    Lee una carpeta de Drive y detecta qué tiene cada subcarpeta.
    Retorna dict con estado de LOGOS, IMAGENES, OTROS, CSV
    """
    global driver
    if not driver:
        if not iniciar_navegador():
            return None
    try:
        driver.get(url_carpeta)
        time.sleep(4)
        
        texto = driver.find_element(By.TAG_NAME, "body").text
        
        resultado = {
            "logos": "vacia",
            "imagenes": "vacia",
            "otros": "vacia",
            "csv": "vacio",
            "texto_completo": texto[:2000]
        }
        
        lineas = texto.split("\n")
        for linea in lineas:
            linea_lower = linea.lower()
            if "logo" in linea_lower:
                resultado["logos"] = "tiene contenido"
            if "imagen" in linea_lower or "image" in linea_lower or "foto" in linea_lower:
                resultado["imagenes"] = "tiene contenido"
            if "otros" in linea_lower or "other" in linea_lower:
                resultado["otros"] = "tiene contenido"
            if ".csv" in linea_lower or ".xlsx" in linea_lower or "producto" in linea_lower or "lista" in linea_lower:
                resultado["csv"] = "tiene contenido"

        falta = []
        if resultado["logos"] == "vacia":
            falta.append("logo")
        if resultado["imagenes"] == "vacia":
            falta.append("imagenes de productos")
        if resultado["csv"] == "vacio":
            falta.append("lista de productos (CSV)")
            
        resultado["falta"] = falta
        resultado["completo"] = len(falta) == 0
        
        return resultado
        
    except Exception as e:
        return {"error": str(e), "falta": [], "completo": False}

def buscar_cliente_notion(nombre_cliente, url_base_notion):
    """
    Busca un cliente en la base de datos de Notion por nombre.
    Retorna la URL de su ficha.
    """
    global driver
    if not driver:
        if not iniciar_navegador():
            return None
    try:
        driver.get(url_base_notion)
        time.sleep(4)
        
        texto = driver.find_element(By.TAG_NAME, "body").text
        
        nombre_lower = nombre_cliente.lower()
        lineas = texto.split("\n")
        for i, linea in enumerate(lineas):
            if nombre_lower in linea.lower():
                return {"encontrado": True, "linea": linea, "contexto": "\n".join(lineas[max(0,i-2):i+5])}
        
        return {"encontrado": False}
        
    except Exception as e:
        return {"error": str(e)}

def leer_typeform_google_doc(url_doc):
    """
    Lee el contenido de un Google Doc con el brief del Typeform.
    """
    global driver
    if not driver:
        if not iniciar_navegador():
            return ""
    try:
        driver.get(url_doc)
        time.sleep(5)
        
        texto = driver.find_element(By.TAG_NAME, "body").text
        return texto[:5000]
        
    except Exception as e:
        return "Error: " + str(e)
def iniciar_navegador_visible():
    global driver
    try:
        from selenium.webdriver.firefox.service import Service
        from webdriver_manager.firefox import GeckoDriverManager
        opciones = Options()
        servicio = Service(GeckoDriverManager().install())
        driver = webdriver.Firefox(service=servicio, options=opciones)
        driver.set_page_load_timeout(30)
        return True
    except Exception as e:
        print("Error: " + str(e))
        return False
if __name__ == "__main__":
    print("Probando navegador...")
    if iniciar_navegador():
        print("OK - Navegador funcionando")
        cerrar_navegador()
    else:
        print("Error - No se pudo iniciar el navegador")
