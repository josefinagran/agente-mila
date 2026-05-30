import navegador
import time
import json

print("Abriendo Notion para login...")
navegador.iniciar_navegador_visible()
navegador.driver.get("https://www.notion.so/login")
print("Loguéate en Notion en la ventana que se abrió")
print("Cuando termines de loguearte presioná Enter aquí...")
input()
cookies = navegador.driver.get_cookies()
with open(r"C:\asistente\notion_cookies.json", "w") as f:
    json.dump(cookies, f)
print("Cookies guardadas correctamente")
navegador.cerrar_navegador()