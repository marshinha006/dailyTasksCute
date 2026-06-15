"""
Daily Tasks - Bot do Telegram
Recebe mensagens em linguagem natural (ex: "lembrar de comprar pao as 18:00")
e cria tarefas no Supabase, que sincroniza com o app Windows e o tablet.
"""

import json
import os
import re
import time
import requests
from datetime import datetime, timedelta

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(BASE_DIR, "config.json")
OFFSET_PATH = os.path.join(BASE_DIR, "bot_offset.json")


# ---------- Config ----------
def load_config():
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def _supabase_headers(config):
    key = config.get("supabase_key")
    return {
        "apikey": key,
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json"
    }


def _supabase_url(config):
    return config.get("supabase_url", "").rstrip("/")


# ---------- Telegram ----------
def telegram_api(config, method, params=None):
    token = config["telegram_token"]
    url = f"https://api.telegram.org/bot{token}/{method}"
    try:
        resp = requests.get(url, params=params, timeout=35)
        return resp.json()
    except Exception as e:
        print("Erro na API do Telegram:", e)
        return None


def send_message(config, chat_id, text):
    telegram_api(config, "sendMessage", {"chat_id": chat_id, "text": text})


def load_offset():
    if os.path.exists(OFFSET_PATH):
        try:
            with open(OFFSET_PATH, "r", encoding="utf-8") as f:
                return json.load(f).get("offset", 0)
        except (json.JSONDecodeError, OSError):
            pass
    return 0


def save_offset(offset):
    with open(OFFSET_PATH, "w", encoding="utf-8") as f:
        json.dump({"offset": offset}, f)


# ---------- Supabase ----------
def create_task_remote(config, text, due_dt):
    url = f"{_supabase_url(config)}/tasks"
    payload = {
        "text": text,
        "due_datetime": due_dt.strftime("%Y-%m-%dT%H:%M:00"),
        "done": False,
        "source": "telegram"
    }
    headers = _supabase_headers(config)
    headers["Prefer"] = "return=representation"
    try:
        resp = requests.post(url, headers=headers, json=payload, timeout=10)
        if resp.status_code in (200, 201):
            rows = resp.json()
            return rows[0] if rows else None
        print("Erro ao criar tarefa:", resp.status_code, resp.text)
        return None
    except Exception as e:
        print("Erro de conexao com Supabase:", e)
        return None


def list_pending_tasks(config):
    url = f"{_supabase_url(config)}/tasks?select=*&done=eq.false&order=due_datetime.asc"
    try:
        resp = requests.get(url, headers=_supabase_headers(config), timeout=10)
        if resp.status_code == 200:
            return resp.json()
        return []
    except Exception as e:
        print("Erro de conexao com Supabase:", e)
        return []


# ---------- Parsing de linguagem natural ----------
WEEKDAYS = {
    "segunda": 0, "segunda-feira": 0,
    "terca": 1, "terça": 1, "terca-feira": 1, "terça-feira": 1,
    "quarta": 2, "quarta-feira": 2,
    "quinta": 3, "quinta-feira": 3,
    "sexta": 4, "sexta-feira": 4,
    "sabado": 5, "sábado": 5,
    "domingo": 6,
}

PREFIX_PATTERNS = [
    r"^lembrar(\s+de)?\s+",
    r"^lembre(\s+de)?\s+",
    r"^me\s+lembr[ae]\s+(de\s+)?",
    r"^adicionar\s+(tarefa\s+)?",
    r"^nova\s+tarefa\s*:?\s*",
    r"^tarefa\s*:?\s*",
    r"^criar\s+tarefa\s*:?\s*",
]

TIME_PATTERN = re.compile(
    r"(?:(?:as|às|para\s+as|para\s+às|a\s+partir\s+das)\s*)?(\d{1,2})[:h](\d{2})\b",
    re.IGNORECASE
)

RELATIVE_DAY_PATTERN = re.compile(
    r"\b(hoje|amanha|amanhã|depois\s+de\s+amanha|depois\s+de\s+amanhã)\b",
    re.IGNORECASE
)

WEEKDAY_PATTERN = re.compile(
    r"\b(?:na\s+|no\s+|proxima\s+|próxima\s+|proximo\s+|próximo\s+)?("
    + "|".join(WEEKDAYS.keys()) + r")\b",
    re.IGNORECASE
)


def parse_task_message(message_text):
    """
    Extrai (texto_da_tarefa, datetime_de_vencimento) de uma mensagem em
    linguagem natural. Se nao encontrar horario, usa now + 1h.
    Se nao encontrar data, usa hoje (ou o proximo dia, se o horario ja passou).
    """
    text = message_text.strip()
    now = datetime.now()

    lower = text.lower()
    for pat in PREFIX_PATTERNS:
        m = re.match(pat, lower, re.IGNORECASE)
        if m:
            text = text[m.end():]
            lower = text.lower()
            break

    hour, minute = None, None
    tmatch = TIME_PATTERN.search(text)
    if tmatch:
        hour = int(tmatch.group(1))
        minute = int(tmatch.group(2))
        start = tmatch.start()
        before = text[:start]
        before = re.sub(
            r"(às|as|para\s+as|para\s+às|a\s+partir\s+das)\s*$",
            "", before, flags=re.IGNORECASE
        ).rstrip()
        text = (before + " " + text[tmatch.end():]).strip()

    target_date = now.date()
    rmatch = RELATIVE_DAY_PATTERN.search(text)
    if rmatch:
        word = rmatch.group(1).lower()
        if word.startswith("amanha") or word.startswith("amanhã"):
            target_date = (now + timedelta(days=1)).date()
        elif word.startswith("depois"):
            target_date = (now + timedelta(days=2)).date()
        text = (text[:rmatch.start()] + " " + text[rmatch.end():]).strip()
    else:
        wmatch = WEEKDAY_PATTERN.search(text)
        if wmatch:
            day_name = wmatch.group(1).lower()
            target_weekday = WEEKDAYS.get(day_name)
            if target_weekday is not None:
                days_ahead = (target_weekday - now.weekday()) % 7
                if days_ahead == 0:
                    days_ahead = 7
                target_date = (now + timedelta(days=days_ahead)).date()
                text = (text[:wmatch.start()] + " " + text[wmatch.end():]).strip()

    text = re.sub(r"\s{2,}", " ", text).strip(" ,.-")
    if not text:
        text = message_text.strip()

    if hour is not None:
        due = datetime.combine(target_date, datetime.min.time()).replace(
            hour=hour, minute=minute
        )
        if due < now and target_date == now.date() and not rmatch:
            due = due + timedelta(days=1)
    elif target_date != now.date():
        # tem data (dia da semana/relativa) mas sem horario -> usa 09:00 do dia
        due = datetime.combine(target_date, datetime.min.time()).replace(hour=9, minute=0)
    else:
        # sem data nem horario: 1h a partir de agora
        due = now + timedelta(hours=1)
        due = due.replace(second=0, microsecond=0)

    return text, due


# ---------- Loop principal ----------
def handle_message(config, message):
    chat_id = message["chat"]["id"]
    text = message.get("text", "")

    if not text:
        return

    if text.startswith("/start"):
        send_message(
            config, chat_id,
            "🌸 Oi! Sou o seu bot de tarefas.\n\n"
            "Me manda algo como:\n"
            "• \"lembrar de comprar pão às 18:00\"\n"
            "• \"reuniao com o time amanha as 09:30\"\n"
            "• \"levar o lixo na sexta\"\n\n"
            "E eu adiciono na sua lista, que aparece no Windows e no tablet! 💖\n\n"
            "Comandos:\n"
            "/lista - mostra suas tarefas pendentes"
        )
        return

    if text.startswith("/lista"):
        tasks = list_pending_tasks(config)
        if not tasks:
            send_message(config, chat_id, "✨ Nenhuma tarefa pendente! Tudo limpo por aqui 🌸")
            return
        lines = ["📋 Suas tarefas pendentes:\n"]
        for t in tasks:
            due = t.get("due_datetime", "")
            try:
                dt = datetime.strptime(due[:16], "%Y-%m-%dT%H:%M")
                due_str = dt.strftime("%d/%m %H:%M")
            except ValueError:
                due_str = due
            lines.append(f"• {t['text']} — 🕐 {due_str}")
        send_message(config, chat_id, "\n".join(lines))
        return

    task_text, due_dt = parse_task_message(text)

    row = create_task_remote(config, task_text, due_dt)
    if row:
        due_str = due_dt.strftime("%d/%m às %H:%M")
        send_message(
            config, chat_id,
            f"✅ Tarefa adicionada!\n📝 {task_text}\n🕐 {due_str}"
        )
    else:
        send_message(
            config, chat_id,
            "😢 Não consegui salvar a tarefa. Tente de novo em alguns instantes."
        )


def main():
    config = load_config()
    offset = load_offset()

    print("Bot iniciado. Aguardando mensagens...")

    while True:
        result = telegram_api(config, "getUpdates", {
            "offset": offset,
            "timeout": 30
        })

        if not result or not result.get("ok"):
            time.sleep(2)
            continue

        for update in result.get("result", []):
            offset = update["update_id"] + 1
            save_offset(offset)

            message = update.get("message")
            if message:
                try:
                    handle_message(config, message)
                except Exception as e:
                    print("Erro ao processar mensagem:", e)


if __name__ == "__main__":
    main()