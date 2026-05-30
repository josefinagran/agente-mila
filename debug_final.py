import requests
import json
import sys
sys.path.insert(0, r'C:\asistente')
from config import NOTION_TOKEN_V2

h = {
    "Cookie": "token_v2=" + NOTION_TOKEN_V2,
    "Content-Type": "application/json",
    "notion-client-version": "23.13.20260404.1601"
}

r = requests.post("https://www.notion.so/api/v3/loadPageChunk",
    headers=h,
    json={
        "pageId": "2ed26541-cafd-8030-b1f1-d41d72872db0",
        "limit": 100,
        "chunkNumber": 0,
        "cursor": {"stack": []},
        "verticalColumns": False
    })

data = r.json()
blocks = data.get("recordMap", {}).get("block", {})

for bid, b in blocks.items():
    v = b.get("value", {})
    props = v.get("properties", {})
    tipo = v.get("type", "")
    if props:
        print("BLOQUE:", bid)
        print("TIPO:", tipo)
        print("PROPS:", json.dumps(props, ensure_ascii=False)[:500])
        print("---")