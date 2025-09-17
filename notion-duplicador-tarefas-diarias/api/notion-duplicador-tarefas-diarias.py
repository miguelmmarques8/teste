import requests
from datetime import datetime, timedelta
import copy

# --- CONFIGURAÇÕES ---
NOTION_TOKEN = "ntn_Z4155299709aiFp0zyY7yNFuj0QfBHJwNEJZ5D5LNGk48o"
DATABASE_ID = "2710f7acd77d803687dad0079a7268ec"
TEMPLATE_PAGE_ID = "2710f7acd77d80458c54e20bb71b1ee1"
DAYS_TO_ADD = 365

HEADERS = {
    "Authorization": f"Bearer {NOTION_TOKEN}",
    "Content-Type": "application/json",
    "Notion-Version": "2022-06-28"
}

# Emoji de pin para callouts
CALLOUT_ICON = {"type": "emoji", "emoji": "📌"}

# ----------------- utilitários -----------------
def get_template_page_icon(template_page_id):
    url = f"https://api.notion.com/v1/pages/{template_page_id}"
    resp = requests.get(url, headers=HEADERS)
    if resp.status_code == 200:
        data = resp.json()
        icon = data.get("icon")
        if isinstance(icon, dict) and icon:
            return icon
    else:
        print(f"⚠️ Não foi possível ler icon da página do template: {resp.status_code} {resp.text}")
    return None


def fetch_block_children(block_id):
    url = f"https://api.notion.com/v1/blocks/{block_id}/children"
    children = []
    next_cursor = None

    while True:
        params = {}
        if next_cursor:
            params["start_cursor"] = next_cursor

        resp = requests.get(url, headers=HEADERS, params=params)
        if resp.status_code != 200:
            print(f"❌ Erro ao buscar children do bloco {block_id}: {resp.status_code} {resp.text}")
            break

        data = resp.json()
        for b in data.get("results", []):
            children.append(sanitize_block_for_creation(b))

        if not data.get("has_more"):
            break
        next_cursor = data.get("next_cursor")

    return children


def sanitize_block_for_creation(block):
    block_type = block.get("type")
    content = dict(block.get(block_type, {}) or {})

    # Remove campos não aceitos no payload
    for k in ("id", "created_time", "last_edited_time", "created_by", "last_edited_by"):
        content.pop(k, None)

    # Remove chaves cujo valor seja None
    keys_to_delete = [k for k, v in content.items() if v is None]
    for k in keys_to_delete:
        content.pop(k, None)

    # Callouts: usa emoji de pin
    if block_type == "callout":
        content["icon"] = CALLOUT_ICON

    # Se o bloco tem filhos -> busca recursivamente e injeta children
    if block.get("has_children"):
        content["children"] = fetch_block_children(block["id"])
    else:
        if block_type in ("column", "column_list", "toggle"):
            content["children"] = []

    return {"type": block_type, block_type: content}


def get_template_children(template_page_id):
    return fetch_block_children(template_page_id)


def get_existing_dates():
    url = f"https://api.notion.com/v1/databases/{DATABASE_ID}/query"
    dates = []
    payload = {}
    has_more = True

    while has_more:
        resp = requests.post(url, headers=HEADERS, json=payload)
        if resp.status_code != 200:
            print(f"❌ Erro ao ler database: {resp.status_code} {resp.text}")
            break

        data = resp.json()
        for result in data.get("results", []):
            props = result.get("properties", {})
            if "Data" in props and props["Data"].get("date") and props["Data"]["date"].get("start"):
                try:
                    dates.append(datetime.strptime(props["Data"]["date"]["start"], "%Y-%m-%d"))
                except Exception:
                    pass

        has_more = data.get("has_more", False)
        if has_more:
            payload["start_cursor"] = data.get("next_cursor")

    return sorted(dates)


def create_database_entry(date, template_children, page_icon=None):
    url = "https://api.notion.com/v1/pages"
    children_copy = copy.deepcopy(template_children)

    payload = {
        "parent": {"database_id": DATABASE_ID},
        "properties": {
            "Nome": {"title": [{"type": "text", "text": {"content": "Tarefas Diárias"}}]},
            "Data": {"date": {"start": date.strftime("%Y-%m-%d")}}
        },
        "children": children_copy
    }

    if page_icon:
        payload["icon"] = page_icon

    resp = requests.post(url, headers=HEADERS, json=payload)
    if 200 <= resp.status_code < 300:
        data = resp.json()
        page_url = data.get("url")
        print(f"✅ Criado: {date.strftime('%d/%m/%Y')}  → {page_url}")
    else:
        print(f"❌ Erro ao criar {date.strftime('%d/%m/%Y')}: {resp.status_code} {resp.text}")


# ----------------- execução -----------------
if __name__ == "__main__":
    page_icon = get_template_page_icon(TEMPLATE_PAGE_ID)
    if page_icon:
        print("ℹ️ Icono da página do template detectado e será aplicado às novas páginas.")
    else:
        print("ℹ️ Template não tem icon válido ou não foi possível ler. As páginas serão criadas sem icon.")

    print("🔁 A obter o conteúdo do template (children)...")
    template_children = get_template_children(TEMPLATE_PAGE_ID)
    if not template_children:
        print("⚠️ Aviso: template vazio ou não encontrado. As páginas serão criadas sem conteúdo principal.")

    existing_dates = get_existing_dates()
    if existing_dates:
        start_date = existing_dates[-1] + timedelta(days=1)
    else:
        start_date = datetime.today()

    end_date = start_date + timedelta(days=DAYS_TO_ADD - 1)

    print(f"📅 Criando entradas de {start_date.strftime('%d/%m/%Y')} até {end_date.strftime('%d/%m/%Y')}...")

    current_date = start_date
    while current_date <= end_date:
        create_database_entry(current_date, template_children, page_icon=page_icon)
        current_date += timedelta(days=1)

    print(f"✅ Concluído ({DAYS_TO_ADD} dias).")
