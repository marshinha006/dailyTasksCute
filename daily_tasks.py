"""
Daily Tasks - Widget de tarefas com notificacao no Telegram
Tema: "to do list" rosa/branco com coelhinho
"""

import json
import os
import threading
import time
import calendar
import requests
import tkinter as tk
from tkinter import messagebox
from datetime import datetime, timedelta
import pystray
from PIL import Image, ImageDraw

# ---------- Caminhos ----------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(BASE_DIR, "config.json")
POS_PATH = os.path.join(BASE_DIR, "widget_position.json")

# ---------- Cores (tema "to do list" rosa/branco) ----------
COLOR_OUTER = "#F4A6B7"     # rosa de fundo (moldura)
COLOR_BG = "#FFFFFF"        # branco do cartao
COLOR_PRIMARY = "#F7C6CF"   # rosa claro
COLOR_ACCENT = "#7A2E3A"    # bordo (titulo/linhas)
COLOR_TEXT = "#7A2E3A"      # bordo (texto)
COLOR_DONE = "#F9DCE3"      # rosa bem clarinho p/ concluido
COLOR_BTN = "#F7C6CF"       # rosa botao
COLOR_LINE = "#C98A95"      # linhas do checklist
COLOR_HIGHLIGHT = "#FFE066" # destaque amarelinho p/ tarefa vencida

FONT_TITLE = ("Comic Sans MS", 18, "bold")
FONT_NORMAL = ("Segoe UI", 10)
FONT_SMALL = ("Segoe UI", 9)
TASK_PLACEHOLDER = "nova tarefa..."

BASE_TASK_FONT_SIZE = 9
BASE_TIME_FONT_SIZE = 8

WIDGET_WIDTH = 340
WIDGET_HEIGHT = 480
MIN_WIDTH = 260
MIN_HEIGHT = 320
MONTH_NAMES = (
    "", "Janeiro", "Fevereiro", "Marco", "Abril", "Maio", "Junho",
    "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"
)
ICON_BUNNY = "\U0001F430"
ICON_CALENDAR = "\U0001F4C5"
ICON_ADD = "\u2795"
ICON_TEST = "\U0001F9EA"
ICON_RESIZE = "\u2921"
ICON_NOTE = "\U0001F4DD"
ICON_CLOCK = "\U0001F550"
ICON_CHECK = "\u2705"
ICON_HEART = "\U0001F496"
ICON_LETTER = "\U0001F48C"
ICON_DELETE = "\u2715"
ICON_ALARM = "\u23F0"


# ---------- Funcoes utilitarias ----------
def load_config():
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def _supabase_headers():
    config = load_config()
    key = config.get("supabase_key")
    return {
        "apikey": key,
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json"
    }


def _supabase_url():
    config = load_config()
    return config.get("supabase_url", "").rstrip("/")


def load_tasks():
    """Busca todas as tarefas no Supabase, ordenadas por data."""
    try:
        url = f"{_supabase_url()}/tasks?select=*&order=due_datetime.asc"
        resp = requests.get(url, headers=_supabase_headers(), timeout=10)
        if resp.status_code != 200:
            print("Erro ao buscar tarefas:", resp.status_code, resp.text)
            return []
        rows = resp.json()
        # converte para o formato interno usado pela UI
        tasks = []
        for r in rows:
            due = r.get("due_datetime", "")
            # due_datetime vem como "2026-06-14T09:00:00" -> "2026-06-14 09:00"
            dt_str = due.replace("T", " ")[:16] if due else ""
            tasks.append({
                "id": r["id"],
                "text": r.get("text", ""),
                "datetime": dt_str,
                "done": r.get("done", False)
            })
        return tasks
    except Exception as e:
        print("Erro de conexao com Supabase (load_tasks):", e)
        return []


def create_task_remote(text, due_dt):
    """Cria uma tarefa no Supabase. Retorna o registro criado (com id) ou None."""
    try:
        url = f"{_supabase_url()}/tasks"
        payload = {
            "text": text,
            "due_datetime": due_dt.strftime("%Y-%m-%dT%H:%M:00"),
            "done": False,
            "source": "windows"
        }
        headers = _supabase_headers()
        headers["Prefer"] = "return=representation"
        resp = requests.post(url, headers=headers, json=payload, timeout=10)
        if resp.status_code in (200, 201):
            rows = resp.json()
            return rows[0] if rows else None
        print("Erro ao criar tarefa:", resp.status_code, resp.text)
        return None
    except Exception as e:
        print("Erro de conexao com Supabase (create_task):", e)
        return None


def update_task_remote(task_id, fields):
    """Atualiza campos de uma tarefa (ex: {'done': True})."""
    try:
        url = f"{_supabase_url()}/tasks?id=eq.{task_id}"
        resp = requests.patch(url, headers=_supabase_headers(), json=fields, timeout=10)
        return resp.status_code in (200, 204)
    except Exception as e:
        print("Erro de conexao com Supabase (update_task):", e)
        return False


def delete_task_remote(task_id):
    """Remove uma tarefa pelo id."""
    try:
        url = f"{_supabase_url()}/tasks?id=eq.{task_id}"
        resp = requests.delete(url, headers=_supabase_headers(), timeout=10)
        return resp.status_code in (200, 204)
    except Exception as e:
        print("Erro de conexao com Supabase (delete_task):", e)
        return False


def cleanup_completed_tasks_before_today(today):
    """Remove tarefas concluidas de dias anteriores."""
    try:
        cutoff = today.strftime("%Y-%m-%dT00:00:00")
        url = f"{_supabase_url()}/tasks?done=is.true&due_datetime=lt.{cutoff}"
        resp = requests.delete(url, headers=_supabase_headers(), timeout=10)
        if resp.status_code in (200, 204):
            return True
        print("Erro ao limpar tarefas concluidas:", resp.status_code, resp.text)
        return False
    except Exception as e:
        print("Erro de conexao com Supabase (cleanup_completed_tasks):", e)
        return False


def load_position():
    if os.path.exists(POS_PATH):
        try:
            with open(POS_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            pass
    return None


def save_position(x, y, width=None, height=None):
    data = {"x": x, "y": y}
    if width is not None:
        data["width"] = width
    if height is not None:
        data["height"] = height
    with open(POS_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f)


def send_telegram_message(text):
    config = load_config()
    token = config.get("telegram_token")
    chat_id = config.get("chat_id")
    if not token or not chat_id or chat_id == "COLOQUE_SEU_CHAT_ID_AQUI":
        print("Telegram nao configurado (faltou chat_id).")
        return False
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    try:
        resp = requests.post(url, data={"chat_id": chat_id, "text": text}, timeout=10)
        return resp.status_code == 200
    except Exception as e:
        print("Erro ao enviar Telegram:", e)
        return False


# ---------- Posicionamento na tela secundaria ----------
def get_secondary_monitor_geometry():
    try:
        from screeninfo import get_monitors
        monitors = get_monitors()
        if len(monitors) > 1:
            for m in monitors:
                if not m.is_primary:
                    return m
            return monitors[1]
        else:
            return monitors[0]
    except Exception as e:
        print("screeninfo indisponivel, usando fallback:", e)

        class Fallback:
            x, y, width, height = 0, 0, 1920, 1080

        return Fallback()


# ---------- Widget principal (to-do list flutuante) ----------
class TodoWidget:
    def __init__(self, root, stop_event):
        self.root = root
        self.stop_event = stop_event
        self.notified_ids = set()
        self._initialized_overdue = False
        self.tasks_cache = []
        self.last_done_cleanup_date = None
        self.selected_due_date = datetime.now().date()
        self.calendar_popup = None
        self.task_placeholder_active = False

        self.root.overrideredirect(True)       # sem borda do Windows
        self.root.attributes("-topmost", True)  # sempre por cima
        self.root.configure(bg=COLOR_OUTER)

        self.set_initial_position()

        # ---- Moldura externa rosa ----
        self.outer = tk.Frame(self.root, bg=COLOR_OUTER)
        self.outer.pack(fill="both", expand=True, padx=10, pady=10)

        # ---- Barra de titulo (arrastavel) ----
        self.titlebar = tk.Frame(self.outer, bg=COLOR_OUTER, cursor="fleur")
        self.titlebar.pack(fill="x", pady=(0, 4))

        self.title_lbl = tk.Label(
            self.titlebar, text="to do list",
            font=("Brush Script MT", 22, "italic"),
            bg=COLOR_OUTER, fg=COLOR_ACCENT
        )
        self.title_lbl.pack(side="left", padx=(8, 0))

        self.bunny_lbl = tk.Label(
            self.titlebar, text=ICON_BUNNY, font=("Segoe UI Emoji", 22),
            bg=COLOR_OUTER, fg=COLOR_ACCENT
        )
        self.bunny_lbl.pack(side="right", padx=(0, 4))

        # botao minimizar
        self.min_btn = tk.Button(
            self.titlebar, text="-", font=("Segoe UI", 10, "bold"),
            bg=COLOR_PRIMARY, fg=COLOR_ACCENT, relief="flat",
            width=2, cursor="hand2", command=self.minimize_to_tray
        )
        self.min_btn.pack(side="right", padx=2)

        # ---- Cartao branco ----
        self.card = tk.Frame(self.outer, bg=COLOR_BG, bd=0)
        self.card.pack(fill="both", expand=True)

        # linha sublinhado do titulo
        tk.Frame(self.card, bg=COLOR_ACCENT, height=2).pack(fill="x", padx=16, pady=(12, 8))

        # ---- Area de scroll da lista ----
        list_container = tk.Frame(self.card, bg=COLOR_BG)
        list_container.pack(fill="both", expand=True, padx=10, pady=(0, 6))

        self.canvas = tk.Canvas(list_container, bg=COLOR_BG, highlightthickness=0)
        self.canvas.pack(side="left", fill="both", expand=True)

        self.scrollable_frame = tk.Frame(self.canvas, bg=COLOR_BG)
        self.scrollable_window = self.canvas.create_window((0, 0), window=self.scrollable_frame, anchor="nw")
        self.scrollable_frame.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        )
        self.canvas.bind("<Configure>", self.resize_scrollable_frame)

        # ---- Linha de adicionar nova tarefa ----
        add_frame = tk.Frame(self.card, bg=COLOR_BG)
        add_frame.pack(fill="x", padx=12, pady=(0, 4))

        self.entry_text = tk.Entry(add_frame, font=FONT_SMALL, relief="flat",
                                    bg=COLOR_DONE, fg=COLOR_TEXT)
        self._show_task_placeholder()
        self.entry_text.bind("<FocusIn>", self._clear_placeholder)
        self.entry_text.bind("<Button-1>", self._clear_placeholder)
        self.entry_text.bind("<FocusOut>", self._restore_placeholder)
        self.entry_text.bind("<Return>", self.add_task_from_widget)
        self.entry_text.pack(side="left", fill="x", expand=True, ipady=4, padx=(0, 4))

        self.calendar_btn = tk.Button(
            add_frame, text=ICON_CALENDAR, font=FONT_SMALL, bg=COLOR_BTN, fg=COLOR_TEXT,
            relief="flat", cursor="hand2", command=self.open_due_picker, width=2
        )
        self.calendar_btn.pack(side="left", padx=(0, 4))

        time_frame = tk.Frame(add_frame, bg=COLOR_DONE)
        time_frame.pack(side="left", padx=(0, 4), ipady=1)

        self.hour_var = tk.StringVar()
        self.minute_var = tk.StringVar()
        self.hour_spin = tk.Spinbox(
            time_frame, from_=0, to=23, wrap=True, format="%02.0f",
            textvariable=self.hour_var, width=2, font=FONT_SMALL,
            justify="center", relief="flat", bd=0,
            bg=COLOR_DONE, fg=COLOR_TEXT, buttonbackground=COLOR_PRIMARY
        )
        self.hour_spin.pack(side="left", ipady=2)
        self.hour_spin.bind("<Return>", self.add_task_from_widget)

        tk.Label(
            time_frame, text=":", font=FONT_SMALL,
            bg=COLOR_DONE, fg=COLOR_TEXT
        ).pack(side="left")

        self.minute_spin = tk.Spinbox(
            time_frame, from_=0, to=59, increment=5, wrap=True, format="%02.0f",
            textvariable=self.minute_var, width=2, font=FONT_SMALL,
            justify="center", relief="flat", bd=0,
            bg=COLOR_DONE, fg=COLOR_TEXT, buttonbackground=COLOR_PRIMARY
        )
        self.minute_spin.pack(side="left", ipady=2)
        self.minute_spin.bind("<Return>", self.add_task_from_widget)
        self._set_default_time()

        add_btn = tk.Button(
            add_frame, text=ICON_ADD, font=FONT_SMALL, bg=COLOR_BTN, fg=COLOR_TEXT,
            relief="flat", cursor="hand2", command=self.add_task_from_widget
        )
        add_btn.pack(side="left")

        # ---- Rodape: testar telegram + handle de resize ----
        self.footer = tk.Frame(self.card, bg=COLOR_BG)
        self.footer.pack(fill="x", pady=(0, 8))

        footer_inner = tk.Frame(self.footer, bg=COLOR_BG)
        footer_inner.pack(fill="x")

        tk.Button(
            footer_inner, text=f"{ICON_TEST} testar telegram", font=("Segoe UI", 8),
            bg=COLOR_BG, fg=COLOR_LINE, relief="flat", cursor="hand2",
            command=self.test_telegram
        ).pack(side="left", expand=True)

        self.resize_handle = tk.Label(
            footer_inner, text=ICON_RESIZE, font=("Segoe UI", 12, "bold"),
            bg=COLOR_BG, fg=COLOR_LINE, cursor="sizing"
        )
        self.resize_handle.pack(side="right", padx=(0, 6))
        self.resize_handle.bind("<ButtonPress-1>", self.start_resize)
        self.resize_handle.bind("<B1-Motion>", self.do_resize)
        self.resize_handle.bind("<ButtonRelease-1>", self.stop_resize)

        # liga eventos de arrastar na barra de titulo e no titulo
        for widget in (self.titlebar, self.title_lbl, self.bunny_lbl):
            widget.bind("<ButtonPress-1>", self.start_move)
            widget.bind("<B1-Motion>", self.do_move)
            widget.bind("<ButtonRelease-1>", self.stop_move)

        self.refresh_list()

    # ---------- Inicializacao ----------
    def _mark_overdue_as_notified(self, tasks):
        """Evita reenviar lembretes de tarefas que ja venceram em sessoes anteriores."""
        now = datetime.now()
        for task in tasks:
            if task.get("done"):
                continue
            try:
                due = datetime.strptime(task["datetime"], "%Y-%m-%d %H:%M")
            except (KeyError, ValueError):
                continue
            if now >= due:
                self.notified_ids.add(task.get("id"))

    # ---------- Drag handlers ----------
    def start_move(self, event):
        self._drag_x = event.x_root - self.root.winfo_x()
        self._drag_y = event.y_root - self.root.winfo_y()

    def do_move(self, event):
        x = event.x_root - self._drag_x
        y = event.y_root - self._drag_y
        self.root.geometry(f"+{x}+{y}")

    def stop_move(self, event):
        save_position(self.root.winfo_x(), self.root.winfo_y(),
                       self.root.winfo_width(), self.root.winfo_height())

    # ---------- Resize handlers ----------
    def start_resize(self, event):
        self._resize_start_w = self.root.winfo_width()
        self._resize_start_h = self.root.winfo_height()
        self._resize_start_x = event.x_root
        self._resize_start_y = event.y_root

    def do_resize(self, event):
        dx = event.x_root - self._resize_start_x
        dy = event.y_root - self._resize_start_y
        new_w = max(MIN_WIDTH, self._resize_start_w + dx)
        new_h = max(MIN_HEIGHT, self._resize_start_h + dy)
        self.root.geometry(f"{new_w}x{new_h}")

        # atualiza fontes com throttle (evita travar durante o arraste)
        now = time.time()
        if now - getattr(self, "_last_resize_refresh", 0) > 0.12:
            self._last_resize_refresh = now
            self.refresh_list()

    def stop_resize(self, event):
        save_position(self.root.winfo_x(), self.root.winfo_y(),
                       self.root.winfo_width(), self.root.winfo_height())
        self.refresh_list()

    def resize_scrollable_frame(self, event):
        self.canvas.itemconfigure(self.scrollable_window, width=event.width)

    # ---------- Posicao inicial ----------
    def set_initial_position(self):
        pos = load_position()
        if pos:
            w = pos.get("width", WIDGET_WIDTH)
            h = pos.get("height", WIDGET_HEIGHT)
            self.root.geometry(f"{w}x{h}+{pos['x']}+{pos['y']}")
            return

        mon = get_secondary_monitor_geometry()
        margin = 30
        x = mon.x + mon.width - WIDGET_WIDTH - margin
        y = mon.y + margin
        self.root.geometry(f"{WIDGET_WIDTH}x{WIDGET_HEIGHT}+{x}+{y}")

    # ---------- Placeholder do entry ----------
    def _clear_placeholder(self, event):
        if self.task_placeholder_active:
            self.entry_text.delete(0, tk.END)
            self.entry_text.configure(fg=COLOR_TEXT)
            self.task_placeholder_active = False

    def _restore_placeholder(self, event=None):
        if not self.entry_text.get().strip():
            self._show_task_placeholder()

    def _show_task_placeholder(self):
        self.entry_text.delete(0, tk.END)
        self.entry_text.insert(0, TASK_PLACEHOLDER)
        self.entry_text.configure(fg=COLOR_LINE)
        self.task_placeholder_active = True

    # ---------- Seletor de data ----------
    def open_due_picker(self):
        if self.calendar_popup is not None and self.calendar_popup.winfo_exists():
            self.calendar_popup.destroy()
            self.calendar_popup = None
            return

        self.calendar_month = self.selected_due_date.replace(day=1)
        popup = tk.Frame(self.card, bg=COLOR_PRIMARY)
        self.calendar_popup = popup
        popup.pack(fill="x", padx=12, pady=(2, 6), before=self.footer)
        self.render_calendar()

    def position_calendar_popup(self):
        return

    def render_calendar(self):
        if self.calendar_popup is None or not self.calendar_popup.winfo_exists():
            return

        for widget in self.calendar_popup.winfo_children():
            widget.destroy()

        year = self.calendar_month.year
        month = self.calendar_month.month
        body = tk.Frame(self.calendar_popup, bg=COLOR_BG)
        body.pack(padx=1, pady=1)

        header = tk.Frame(body, bg=COLOR_PRIMARY)
        header.pack(fill="x")

        tk.Button(
            header, text="<", font=FONT_SMALL, bg=COLOR_PRIMARY, fg=COLOR_TEXT,
            relief="flat", command=lambda: self.change_calendar_month(-1), width=2
        ).pack(side="left")

        tk.Label(
            header, text=f"{MONTH_NAMES[month]} {year}", font=FONT_SMALL,
            bg=COLOR_PRIMARY, fg=COLOR_TEXT
        ).pack(side="left", expand=True)

        tk.Button(
            header, text=">", font=FONT_SMALL, bg=COLOR_PRIMARY, fg=COLOR_TEXT,
            relief="flat", command=lambda: self.change_calendar_month(1), width=2
        ).pack(side="right")

        grid = tk.Frame(body, bg=COLOR_BG)
        grid.pack(padx=6, pady=6)

        day_names = ("Seg", "Ter", "Qua", "Qui", "Sex", "Sab", "Dom")
        for col, name in enumerate(day_names):
            tk.Label(
                grid, text=name, font=("Segoe UI", 8, "bold"),
                bg=COLOR_BG, fg=COLOR_LINE, width=4
            ).grid(row=0, column=col, padx=1, pady=1)

        month_days = calendar.Calendar(firstweekday=0).monthdayscalendar(year, month)
        today = datetime.now().date()
        for row, week in enumerate(month_days, start=1):
            for col, day in enumerate(week):
                if day == 0:
                    tk.Label(grid, text="", bg=COLOR_BG, width=4).grid(row=row, column=col, padx=1, pady=1)
                    continue

                date_value = self.calendar_month.replace(day=day)
                is_selected = date_value == self.selected_due_date
                is_today = date_value == today
                bg = COLOR_ACCENT if is_selected else (COLOR_DONE if is_today else COLOR_BG)
                fg = COLOR_BG if is_selected else COLOR_TEXT
                tk.Button(
                    grid, text=str(day), font=("Segoe UI", 8), bg=bg, fg=fg,
                    activebackground=COLOR_PRIMARY, activeforeground=COLOR_TEXT,
                    relief="flat", width=4, cursor="hand2",
                    command=lambda value=date_value: self.select_due_date(value)
                ).grid(row=row, column=col, padx=1, pady=1)

    def change_calendar_month(self, delta):
        year = self.calendar_month.year
        month = self.calendar_month.month + delta
        if month < 1:
            month = 12
            year -= 1
        elif month > 12:
            month = 1
            year += 1
        self.calendar_month = self.calendar_month.replace(year=year, month=month, day=1)
        self.render_calendar()
        self.position_calendar_popup()

    def select_due_date(self, value):
        self.selected_due_date = value
        if self.calendar_popup is not None and self.calendar_popup.winfo_exists():
            self.calendar_popup.destroy()
        self.calendar_popup = None

    def _set_default_time(self):
        now = datetime.now()
        rounded_minute = (now.minute // 5) * 5
        self.hour_var.set(f"{now.hour:02d}")
        self.minute_var.set(f"{rounded_minute:02d}")

    def _get_selected_time(self):
        hour = int(self.hour_var.get())
        minute = int(self.minute_var.get())
        if not (0 <= hour <= 23 and 0 <= minute <= 59):
            raise ValueError
        return hour, minute

    # ---------- Acoes ----------
    def add_task_from_widget(self, event=None):
        text = "" if self.task_placeholder_active else self.entry_text.get().strip()

        if not text:
            return

        try:
            hour, minute = self._get_selected_time()
            due = datetime.combine(self.selected_due_date, datetime.min.time())
            due = due.replace(hour=hour, minute=minute)
        except ValueError:
            messagebox.showerror("Horario invalido", "Escolha uma hora entre 00:00 e 23:59.")
            return

        self._show_task_placeholder()
        self._set_default_time()
        self.selected_due_date = datetime.now().date()

        def worker():
            row = create_task_remote(text, due)
            if row is None:
                return

            new_id = row["id"]
            # se a tarefa ja nasce "vencida", marca como ja notificada
            if due <= datetime.now():
                self.notified_ids.add(new_id)

            send_telegram_message(
                f"{ICON_NOTE} Nova tarefa criada: {text}\n{ICON_CLOCK} Prevista para: {due.strftime('%d/%m %H:%M')}"
            )
            tasks = load_tasks()
            self.root.after(0, lambda: self.refresh_list(tasks))

        threading.Thread(target=worker, daemon=True).start()

    def toggle_done(self, task_id, new_value):
        def worker():
            update_task_remote(task_id, {"done": new_value})
            tasks = load_tasks()
            self.root.after(0, lambda: self.refresh_list(tasks))
        threading.Thread(target=worker, daemon=True).start()

    def delete_task(self, task_id):
        self.notified_ids.discard(task_id)

        def worker():
            delete_task_remote(task_id)
            tasks = load_tasks()
            self.root.after(0, lambda: self.refresh_list(tasks))
        threading.Thread(target=worker, daemon=True).start()

    def test_telegram(self):
        ok = send_telegram_message(f"{ICON_CHECK} Conexao com Daily Tasks funcionando! Tudo lindo por aqui {ICON_HEART}")
        if ok:
            messagebox.showinfo("Sucesso", f"Mensagem enviada! Confira seu Telegram {ICON_LETTER}")
        else:
            messagebox.showerror(
                "Erro",
                "Nao consegui enviar. Verifique o chat_id no config.json "
                "e se voce ja deu /start no bot."
            )

    # ---------- Escala de fonte ----------
    def get_font_scale(self):
        try:
            current_w = self.root.winfo_width()
        except tk.TclError:
            current_w = WIDGET_WIDTH
        scale = current_w / WIDGET_WIDTH
        # limites para nao ficar minusculo nem gigante demais
        return max(0.75, min(scale, 2.2))

    # ---------- Lista visual ----------
    def refresh_list(self, tasks=None):
        for widget in self.scrollable_frame.winfo_children():
            widget.destroy()

        if tasks is None:
            tasks = self.tasks_cache
        else:
            self.tasks_cache = tasks

        scale = self.get_font_scale()
        task_font = ("Segoe UI", int(BASE_TASK_FONT_SIZE * scale))
        time_font = ("Segoe UI", int(BASE_TIME_FONT_SIZE * scale))
        done_task_font = ("Segoe UI", int(BASE_TASK_FONT_SIZE * scale), "overstrike")
        done_time_font = ("Segoe UI", int(BASE_TIME_FONT_SIZE * scale), "overstrike")
        section_font = ("Segoe UI", int(8 * scale), "bold")
        empty_font = ("Segoe UI", int(BASE_TASK_FONT_SIZE * scale))
        available_width = max(self.canvas.winfo_width(), self.root.winfo_width() - 60)
        wrap = max(120, int(available_width - (92 * scale)))

        if not tasks:
            tk.Label(
                self.scrollable_frame, text="nenhuma tarefinha ainda...",
                font=empty_font, bg=COLOR_BG, fg=COLOR_LINE
            ).pack(pady=10)
            return

        now = datetime.now()
        today = now.date()
        tomorrow = today + timedelta(days=1)
        grouped_tasks = {
            "Hoje": [],
            "Amanha": [],
            "Futuras": [],
            "Feitas": []
        }

        def parsed_due(task):
            try:
                return datetime.strptime(task["datetime"], "%Y-%m-%d %H:%M")
            except (KeyError, ValueError):
                return None

        for task in tasks:
            due = parsed_due(task)
            if task.get("done"):
                grouped_tasks["Feitas"].append((task, due))
            elif due is None or due.date() <= today:
                grouped_tasks["Hoje"].append((task, due))
            elif due.date() == tomorrow:
                grouped_tasks["Amanha"].append((task, due))
            else:
                grouped_tasks["Futuras"].append((task, due))

        for group in grouped_tasks.values():
            group.sort(key=lambda item: item[1] or datetime.max)

        def draw_section(title):
            tk.Label(
                self.scrollable_frame, text=title, font=section_font,
                bg=COLOR_BG, fg=COLOR_ACCENT, anchor="w"
            ).pack(fill="x", padx=4, pady=(8, 2))

        def draw_task(task, due):
            is_done = task.get("done")

            is_overdue = (due is not None and now >= due and not is_done)
            row_bg = COLOR_HIGHLIGHT if is_overdue else COLOR_BG

            row = tk.Frame(self.scrollable_frame, bg=row_bg)
            row.pack(fill="x", pady=2)

            check_var = tk.BooleanVar(value=is_done)
            chk = tk.Checkbutton(
                row, variable=check_var, bg=row_bg, activebackground=row_bg,
                selectcolor=COLOR_BG, fg=COLOR_ACCENT,
                font=task_font,
                command=lambda tid=task["id"], var=check_var: self.toggle_done(tid, var.get())
            )
            chk.pack(side="left")

            label_text = task["text"]
            time_text = ""
            if due is not None:
                time_text = due.strftime("%d/%m %H:%M")
            elif "datetime" in task:
                time_text = task["datetime"][-5:]

            text_frame = tk.Frame(row, bg=row_bg)
            text_frame.pack(side="left", fill="x", expand=True)

            lbl = tk.Label(
                text_frame, text=label_text,
                font=done_task_font if is_done else task_font,
                bg=row_bg, fg=COLOR_TEXT, anchor="w",
                wraplength=wrap, justify="left"
            )
            if is_done:
                lbl.configure(fg=COLOR_LINE)
            lbl.pack(side="top", anchor="w")

            if time_text:
                tk.Label(
                    text_frame, text=f"{ICON_CLOCK} {time_text}",
                    font=done_time_font if is_done else time_font,
                    bg=row_bg, fg=COLOR_LINE, anchor="w"
                ).pack(side="top", anchor="w")

            del_btn = tk.Button(
                row, text=ICON_DELETE, font=time_font, bg=row_bg, fg=COLOR_LINE,
                relief="flat", cursor="hand2",
                command=lambda tid=task["id"]: self.delete_task(tid)
            )
            del_btn.pack(side="right", padx=4)

            tk.Frame(self.scrollable_frame, bg=COLOR_LINE, height=max(1, int(scale))).pack(fill="x", padx=4)

        section_titles = (
            ("Hoje", "Hoje"),
            ("Amanha", "Amanhã"),
            ("Futuras", "Futuras"),
            ("Feitas", "Feitas")
        )
        for key, title in section_titles:
            if not grouped_tasks[key]:
                continue
            draw_section(title)
            for task, due in grouped_tasks[key]:
                draw_task(task, due)

    # ---------- Bandeja ----------
    def minimize_to_tray(self):
        save_position(self.root.winfo_x(), self.root.winfo_y(),
                       self.root.winfo_width(), self.root.winfo_height())
        self.root.withdraw()

    def restore_from_tray(self):
        self.root.deiconify()
        self.root.lift()

    # ---------- Checagem periodica ----------
    def check_tasks_periodically(self):
        if self.stop_event.is_set():
            return

        def worker():
            now = datetime.now()
            today = now.date()
            if self.last_done_cleanup_date != today:
                if cleanup_completed_tasks_before_today(today):
                    self.last_done_cleanup_date = today

            tasks = load_tasks()

            if not self._initialized_overdue:
                self._mark_overdue_as_notified(tasks)
                self._initialized_overdue = True

            needs_refresh = True  # sempre atualiza, pois outros dispositivos podem ter mudado a lista

            for task in tasks:
                if task.get("done"):
                    continue
                try:
                    due = datetime.strptime(task["datetime"], "%Y-%m-%d %H:%M")
                except (KeyError, ValueError):
                    continue

                task_id = task.get("id")
                if now >= due and task_id not in self.notified_ids:
                    self.notified_ids.add(task_id)
                    send_telegram_message(f"{ICON_ALARM} Lembrete: {task['text']}")

            if needs_refresh and not self.stop_event.is_set():
                self.root.after(0, lambda: self.refresh_list(tasks))

            if not self.stop_event.is_set():
                self.root.after(15000, self.check_tasks_periodically)

        threading.Thread(target=worker, daemon=True).start()


# ---------- System tray icon ----------
def create_tray_icon(widget: TodoWidget, root, stop_event):
    def make_image():
        img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        draw.rounded_rectangle((4, 4, 60, 60), radius=14, fill=COLOR_OUTER)
        draw.rounded_rectangle((10, 10, 54, 54), radius=10, fill=COLOR_BG, outline=COLOR_ACCENT, width=2)
        draw.line((18, 24, 46, 24), fill=COLOR_LINE, width=2)
        draw.line((18, 34, 46, 34), fill=COLOR_LINE, width=2)
        draw.line((18, 44, 46, 44), fill=COLOR_LINE, width=2)
        return img

    def on_open(icon, item):
        root.after(0, widget.restore_from_tray)

    def on_exit(icon, item):
        stop_event.set()
        icon.stop()
        root.after(0, root.destroy)
        os._exit(0)

    menu = pystray.Menu(
        pystray.MenuItem("Abrir lista", on_open, default=True),
        pystray.MenuItem("Sair", on_exit)
    )

    icon = pystray.Icon("daily_tasks", make_image(), f"Daily Tasks {ICON_BUNNY}", menu)
    return icon


# ---------- Main ----------
def main():
    root = tk.Tk()
    root.withdraw()

    stop_event = threading.Event()
    widget = TodoWidget(root, stop_event)

    root.deiconify()

    tray_icon = create_tray_icon(widget, root, stop_event)
    tray_thread = threading.Thread(target=tray_icon.run, daemon=True)
    tray_thread.start()

    root.after(1000, widget.check_tasks_periodically)

    root.mainloop()


if __name__ == "__main__":
    main()

