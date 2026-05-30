import requests
import json
import sys
sys.path.insert(0, r'C:\asistente')
from config import NOTION_TOKEN_V2

headers = {
    "Cookie": f"token_v2={NOTION_TOKEN_V2}",
    "Content-Type": "application/json",
    "notion-client-version": "23.13.20260404.1601"
}

data = {
    "requests": [
        {
            "pointer": {
                "table": "block",
                "id": "2ed26541-cafd-8030-b1f1-d41d72872db0"
            },
            "version": -1
        }
    ]
}

r = requests.post("https://www.notion.so/api/v3/syncRecordValues",
                  headers=headers, json=data)

with open(r"C:\asistente\notion_debug3.json", "w", encoding="utf-8") as f:
    json.dump(r.json(), f, ensure_ascii=False, indent=2)

print("Status:", r.status_code)
print("Guardado en notion_debug3.json")