import sqlite3
import shutil
import os
import json

origen = r"C:\Users\josef\AppData\Roaming\Mozilla\Firefox\Profiles\4AMH6qCA.Perfil1\cookies.sqlite"
destino = r"C:\asistente\cookies_temp.sqlite"

shutil.copy2(origen, destino)

conn = sqlite3.connect(destino)
cursor = conn.cursor()
cursor.execute("SELECT name, value, host FROM moz_cookies WHERE host LIKE '%notion%'")
cookies = cursor.fetchall()
conn.close()

print("Cookies de Notion encontradas:", len(cookies))
resultado = []
for nombre, valor, host in cookies:
    print(nombre, "=", valor[:30])
    resultado.append({"name": nombre, "value": valor, "domain": host})

with open(r"C:\asistente\notion_cookies.json", "w") as f:
    json.dump(resultado, f)
print("Guardadas en notion_cookies.json")