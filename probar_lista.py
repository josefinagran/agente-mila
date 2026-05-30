import requests
import sys
sys.path.insert(0, r'C:\asistente')
from config import NOTION_TOKEN_V2

h = {
    "Cookie": "token_v2=" + NOTION_TOKEN_V2,
    "Content-Type": "application/json",
    "notion-client-version": "23.13.20260404.1601"
}

block_ids = [
    "130418a6-b032-4a76-9f5a-cded53c6724d",
    "e84c6f70-d633-4141-bd9e-16cefc5206b3",
    "cce369a1-18f4-4a87-a04c-be0601fdfef1"
]

r = requests.post("https://www.notion.so/api/v3/syncRecordValues",
    headers=h,
    json={
        "requests": [
            {"pointer": {"table": "block", "id": bid}, "version": -1}
            for bid in block_ids
        ]
    })

data = r.json()
blocks = data.get("recordMap", {}).get("block", {})
print("Bloques:", len(blocks))
for bid, bdata in blocks.items():
    v = bdata.get("value", {}).get("value", {})
    props = v.get("properties", {})
    if props:
        nombre = props.get("title", [[""]])[0][0]
        estado = props.get("'!~!", [[""]])[0][0]
        print(estado, "|", nombre[:60])