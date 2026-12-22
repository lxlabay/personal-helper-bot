import os
import time
from pathlib import Path
from urllib.parse import urlparse
from typing import Optional, List

import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from openai import OpenAI
from pathlib import Path

PROMPT_PATH = Path(__file__).parent / "prompt.txt"


# ----------------------------
# ENV / CONFIG
# ----------------------------
env_path = Path(__file__).parent / ".env"
load_dotenv(dotenv_path=env_path, override=True)

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

if not TELEGRAM_BOT_TOKEN:
    raise RuntimeError("TELEGRAM_BOT_TOKEN not found in .env")

if not OPENAI_API_KEY:
    raise RuntimeError("OPENAI_API_KEY not found in .env")

client = OpenAI(
    api_key=OPENAI_API_KEY,
    timeout=180,
    max_retries=0,
)

TELEGRAM_API_BASE = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}"


# ----------------------------
# TELEGRAM HELPERS
# ----------------------------
def send_message(chat_id: str, text: str) -> None:
    url = f"{TELEGRAM_API_BASE}/sendMessage"
    chunk_size = 3500

    for i in range(0, len(text), chunk_size):
        chunk = text[i:i + chunk_size]
        response = requests.post(
            url,
            json={"chat_id": chat_id, "text": chunk},
            timeout=20,
        )
        response.raise_for_status()


from typing import Optional, List

def get_updates(offset: Optional[int] = None) -> List:
    url = f"{TELEGRAM_API_BASE}/getUpdates"
    payload = {"timeout": 30}
    if offset is not None:
        payload["offset"] = offset

    response = requests.post(url, json=payload, timeout=35)
    response.raise_for_status()
    data = response.json()

    if not data.get("ok"):
        raise RuntimeError(f"Telegram getUpdates failed: {data}")

    return data.get("result", [])


# ----------------------------
# ANALYSIS HELPERS
# ----------------------------
def normalize_url(value: str) -> str:
    value = value.strip()
    if not value.startswith(("http://", "https://")):
        value = "https://" + value
    return value


def analyze_site(url: str) -> str:
    url = normalize_url(url)

    response = requests.get(
        url,
        timeout=15,
        headers={
            "User-Agent": "Mozilla/5.0"
        },
    )
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")

    title = soup.title.string.strip() if soup.title and soup.title.string else ""
    h1 = soup.find("h1").get_text(strip=True) if soup.find("h1") else ""

    paragraphs = []
    for p in soup.find_all("p")[:6]:
        text = p.get_text(" ", strip=True)
        if text:
            paragraphs.append(text)

    hostname = urlparse(url).netloc

    return (
        f"URL: {url}\n"
        f"HOST: {hostname}\n"
        f"TITLE: {title}\n"
        f"H1: {h1}\n"
        f"TEXT: {' | '.join(paragraphs)}"
    )


def infer_product_context(site_context: str) -> str:
    try:
        response = client.responses.create(
            model="gpt-5",
            input=f"""
Ниже описание сайта:

{site_context}

Определи максимально конкретно:

1. PRODUCT: что это за продукт (1 строка)
2. DOMAIN: узкий домен
3. ICP: кто платит за продукт
4. SEARCH_SCOPE: какие 3–5 тем новостей нужно отслеживать

ВАЖНО:
- домен должен быть узкий, не общий
- избегай абстракций
- не давай маркетинговую воду

Формат:

PRODUCT:
DOMAIN:
ICP:
SEARCH_SCOPE:
- ...
- ...
- ...
"""
        )
        return response.output_text.strip()

    except Exception as e:
        return f"Ошибка определения контекста: {repr(e)}"


def get_news_and_ideas(context: str) -> str:
    print("DEBUG: start OpenAI web_search request")

    try:
        with open(PROMPT_PATH, "r", encoding="utf-8") as f:
            base_prompt = f.read()

        full_prompt = f"""
Контекст:

{context}

{base_prompt}
"""

        response = client.responses.create(
            model="gpt-5",
            tools=[{"type": "web_search"}],
            input=full_prompt
        )

        print("DEBUG: OpenAI web_search request finished")
        return response.output_text.strip()

    except Exception as e:
        print("DEBUG: OpenAI web_search request failed:", repr(e))
        return f"Ошибка OpenAI: {repr(e)}"

def parse_input(value: str):
    parts = value.split("|")
    main = parts[0].strip()
    period = parts[1].strip() if len(parts) > 1 else "week"

    allowed_periods = {"week", "2w", "month", "3m", "6m"}
    if period not in allowed_periods:
        period = "week"

    return main, period

def handle_product(chat_id: str, url: str, period: str) -> None:
    send_message(chat_id, f"Анализирую продукт ({period})...")
    site_context = analyze_site(url)

    send_message(chat_id, "Определяю контекст...")
    product_context = infer_product_context(site_context)

    context = f"MODE: PRODUCT\nPERIOD: {period}\n{product_context}"

    send_message(chat_id, "Ищу сигнал...")
    result = get_news_and_ideas(context)
    send_message(chat_id, result)


def handle_domain(chat_id: str, domain_text: str, period: str) -> None:
    send_message(chat_id, f"Ищу сигнал по домену ({period})...")
    context = f"MODE: DOMAIN\nDOMAIN: {domain_text}\nPERIOD: {period}"
    result = get_news_and_ideas(context)
    send_message(chat_id, result)


def handle_message(chat_id: str, text: str) -> None:
    text = text.strip()

    if text == "/start" or text == "/help":
        send_message(chat_id, HELP_TEXT)
        return

    if text.startswith("/product "):
        raw = text[len("/product "):].strip()
        if not raw:
            send_message(chat_id, "Укажи URL после /product")
            return

        url, period = parse_input(raw)
        handle_product(chat_id, url, period)
        return

    if text.startswith("/domain "):
        raw = text[len("/domain "):].strip()
        if not raw:
            send_message(chat_id, "Укажи домен после /domain")
            return

        domain_text, period = parse_input(raw)
        handle_domain(chat_id, domain_text, period)
        return

    send_message(chat_id, "Не понял команду.\n\n" + HELP_TEXT)

HELP_TEXT = """Команды:
/product <url> | <period>
/domain <тема> | <period>

/help

Периоды:
week, 2w, month, 3m, 6m

Примеры:
/product https://phoenix.security/ | week
/domain delivery management for product teams | month
"""
# ----------------------------
# BOT LOOP
# ----------------------------
def main() -> None:
    print("Bot started")
    last_update_id = None

    while True:
        try:
            updates = get_updates(last_update_id + 1 if last_update_id is not None else None)

            for update in updates:
                last_update_id = update["update_id"]

                message = update.get("message")
                if not message:
                    continue

                chat_id = str(message["chat"]["id"])
                text = message.get("text", "")

                try:
                    handle_message(chat_id, text)
                except Exception as e:
                    send_message(chat_id, f"Ошибка обработки запроса: {repr(e)}")

        except Exception as e:
            print("Polling error:", repr(e))
            time.sleep(3)


if __name__ == "__main__":
    main()

