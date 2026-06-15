import json
import os
import threading
from datetime import datetime, timedelta

import requests
from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.checkbox import CheckBox
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput


COLOR_OUTER = "#F4A6B7"
COLOR_BG = "#FFFFFF"
COLOR_PRIMARY = "#F7C6CF"
COLOR_ACCENT = "#7A2E3A"
COLOR_TEXT = "#7A2E3A"
COLOR_DONE = "#F9DCE3"
COLOR_LINE = "#C98A95"
COLOR_HIGHLIGHT = "#FFE066"

ICON_CLOCK = "\U0001F550"
ICON_DELETE = "\u2715"


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(BASE_DIR, "config.json")
DESKTOP_CONFIG_PATH = os.path.abspath(os.path.join(BASE_DIR, "..", "config.json"))


def load_config():
    path = CONFIG_PATH if os.path.exists(CONFIG_PATH) else DESKTOP_CONFIG_PATH
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def supabase_headers():
    config = load_config()
    key = config.get("supabase_key")
    return {
        "apikey": key,
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
    }


def supabase_url():
    return load_config().get("supabase_url", "").rstrip("/")


def load_tasks():
    url = f"{supabase_url()}/tasks?select=*&order=due_datetime.asc"
    resp = requests.get(url, headers=supabase_headers(), timeout=10)
    resp.raise_for_status()

    tasks = []
    for row in resp.json():
        due = row.get("due_datetime", "")
        tasks.append(
            {
                "id": row["id"],
                "text": row.get("text", ""),
                "datetime": due.replace("T", " ")[:16] if due else "",
                "done": row.get("done", False),
            }
        )
    return tasks


def create_task(text, due_dt):
    headers = supabase_headers()
    headers["Prefer"] = "return=representation"
    payload = {
        "text": text,
        "due_datetime": due_dt.strftime("%Y-%m-%dT%H:%M:00"),
        "done": False,
        "source": "android",
    }
    resp = requests.post(f"{supabase_url()}/tasks", headers=headers, json=payload, timeout=10)
    resp.raise_for_status()


def update_task(task_id, done):
    url = f"{supabase_url()}/tasks?id=eq.{task_id}"
    resp = requests.patch(url, headers=supabase_headers(), json={"done": done}, timeout=10)
    resp.raise_for_status()


def delete_task(task_id):
    url = f"{supabase_url()}/tasks?id=eq.{task_id}"
    resp = requests.delete(url, headers=supabase_headers(), timeout=10)
    resp.raise_for_status()


def parse_due(task):
    try:
        return datetime.strptime(task["datetime"], "%Y-%m-%d %H:%M")
    except (KeyError, ValueError):
        return None


class DailyTasksAndroid(App):
    def build(self):
        Window.clearcolor = self.hex_to_rgba(COLOR_OUTER)
        self.tasks = []

        root = BoxLayout(orientation="vertical", padding=dp(14), spacing=dp(8))

        title = Label(
            text="to do list",
            size_hint_y=None,
            height=dp(44),
            color=self.hex_to_rgba(COLOR_ACCENT),
            font_size="28sp",
            bold=True,
            halign="left",
            valign="middle",
        )
        title.bind(size=title.setter("text_size"))
        root.add_widget(title)

        self.status_label = Label(
            text="Carregando...",
            size_hint_y=None,
            height=dp(20),
            color=self.hex_to_rgba(COLOR_ACCENT),
            font_size="12sp",
        )
        root.add_widget(self.status_label)

        self.list_box = BoxLayout(orientation="vertical", spacing=dp(6), size_hint_y=None)
        self.list_box.bind(minimum_height=self.list_box.setter("height"))

        scroll = ScrollView(bar_width=dp(4))
        scroll.add_widget(self.list_box)
        root.add_widget(scroll)

        form = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(6))
        self.task_input = TextInput(
            hint_text="nova tarefa...",
            multiline=False,
            background_color=self.hex_to_rgba(COLOR_DONE),
            foreground_color=self.hex_to_rgba(COLOR_TEXT),
            cursor_color=self.hex_to_rgba(COLOR_TEXT),
        )
        self.date_input = TextInput(
            text=datetime.now().strftime("%d/%m"),
            multiline=False,
            size_hint_x=None,
            width=dp(72),
            background_color=self.hex_to_rgba(COLOR_DONE),
            foreground_color=self.hex_to_rgba(COLOR_TEXT),
        )
        self.time_input = TextInput(
            text=datetime.now().strftime("%H:%M"),
            multiline=False,
            size_hint_x=None,
            width=dp(72),
            background_color=self.hex_to_rgba(COLOR_DONE),
            foreground_color=self.hex_to_rgba(COLOR_TEXT),
        )
        add_btn = Button(
            text="+",
            size_hint_x=None,
            width=dp(44),
            background_color=self.hex_to_rgba(COLOR_PRIMARY),
            color=self.hex_to_rgba(COLOR_TEXT),
            on_release=lambda _btn: self.add_task_from_form(),
        )
        form.add_widget(self.task_input)
        form.add_widget(self.date_input)
        form.add_widget(self.time_input)
        form.add_widget(add_btn)
        root.add_widget(form)

        self.refresh_tasks()
        Clock.schedule_interval(lambda _dt: self.refresh_tasks(), 15)
        return root

    def refresh_tasks(self):
        self.status_label.text = "Sincronizando..."
        threading.Thread(target=self._load_worker, daemon=True).start()

    def _load_worker(self):
        try:
            tasks = load_tasks()
            Clock.schedule_once(lambda _dt: self.render_tasks(tasks))
        except Exception as exc:
            Clock.schedule_once(lambda _dt: self.show_error(f"Erro ao carregar: {exc}"))

    def render_tasks(self, tasks):
        self.tasks = tasks
        self.list_box.clear_widgets()
        self.status_label.text = ""

        grouped = self.group_tasks(tasks)
        has_tasks = any(grouped[key] for key in grouped)
        if not has_tasks:
            self.list_box.add_widget(self.make_label("nenhuma tarefinha ainda...", COLOR_LINE))
            return

        for key, title in (
            ("today", "Hoje"),
            ("tomorrow", "Amanha"),
            ("future", "Futuras"),
            ("done", "Feitas"),
        ):
            if not grouped[key]:
                continue
            self.list_box.add_widget(self.make_section(title))
            for task, due in grouped[key]:
                self.list_box.add_widget(self.make_task_row(task, due))

    def group_tasks(self, tasks):
        now = datetime.now()
        today = now.date()
        tomorrow = today + timedelta(days=1)
        grouped = {"today": [], "tomorrow": [], "future": [], "done": []}

        for task in tasks:
            due = parse_due(task)
            if task.get("done"):
                grouped["done"].append((task, due))
            elif due is None or due.date() <= today:
                grouped["today"].append((task, due))
            elif due.date() == tomorrow:
                grouped["tomorrow"].append((task, due))
            else:
                grouped["future"].append((task, due))

        for group in grouped.values():
            group.sort(key=lambda item: item[1] or datetime.max)
        return grouped

    def make_section(self, text):
        return self.make_label(text, COLOR_ACCENT, bold=True, height=dp(28))

    def make_label(self, text, color, bold=False, height=dp(24)):
        label = Label(
            text=text,
            size_hint_y=None,
            height=height,
            color=self.hex_to_rgba(color),
            bold=bold,
            halign="left",
            valign="middle",
        )
        label.bind(size=label.setter("text_size"))
        return label

    def make_task_row(self, task, due):
        done = task.get("done", False)
        overdue = due is not None and datetime.now() >= due and not done
        bg = COLOR_HIGHLIGHT if overdue else COLOR_BG

        row = BoxLayout(
            size_hint_y=None,
            height=dp(64),
            padding=(dp(4), dp(4)),
            spacing=dp(6),
        )

        checkbox = CheckBox(size_hint_x=None, width=dp(36), active=done)
        checkbox.bind(active=lambda _box, value, task_id=task["id"]: self.toggle_task(task_id, value))
        row.add_widget(checkbox)

        text = task.get("text", "")
        if done:
            text = f"[s]{text}[/s]"
        due_text = due.strftime("%d/%m %H:%M") if due else task.get("datetime", "")[-5:]

        task_label = Label(
            text=f"{text}\n[color={COLOR_LINE}]{ICON_CLOCK} {due_text}[/color]",
            markup=True,
            color=self.hex_to_rgba(COLOR_LINE if done else COLOR_TEXT),
            halign="left",
            valign="middle",
        )
        task_label.bind(size=task_label.setter("text_size"))
        row.add_widget(task_label)

        delete_btn = Button(
            text=ICON_DELETE,
            size_hint_x=None,
            width=dp(42),
            background_color=self.hex_to_rgba(bg),
            color=self.hex_to_rgba(COLOR_LINE),
            on_release=lambda _btn, task_id=task["id"]: self.delete_task_by_id(task_id),
        )
        row.add_widget(delete_btn)
        return row

    def add_task_from_form(self):
        text = self.task_input.text.strip()
        if not text:
            return
        try:
            due = self.parse_form_datetime()
        except ValueError:
            self.show_error("Use data DD/MM e hora HH:MM.")
            return

        self.status_label.text = "Criando..."
        threading.Thread(target=self._add_worker, args=(text, due), daemon=True).start()

    def parse_form_datetime(self):
        day, month = [int(part) for part in self.date_input.text.strip().split("/")]
        hour, minute = [int(part) for part in self.time_input.text.strip().split(":")]
        now = datetime.now()
        return now.replace(month=month, day=day, hour=hour, minute=minute, second=0, microsecond=0)

    def _add_worker(self, text, due):
        try:
            create_task(text, due)
            Clock.schedule_once(lambda _dt: self.after_write())
        except Exception as exc:
            Clock.schedule_once(lambda _dt: self.show_error(f"Erro ao criar: {exc}"))

    def toggle_task(self, task_id, done):
        threading.Thread(target=self._toggle_worker, args=(task_id, done), daemon=True).start()

    def _toggle_worker(self, task_id, done):
        try:
            update_task(task_id, done)
            Clock.schedule_once(lambda _dt: self.refresh_tasks())
        except Exception as exc:
            Clock.schedule_once(lambda _dt: self.show_error(f"Erro ao atualizar: {exc}"))

    def delete_task_by_id(self, task_id):
        threading.Thread(target=self._delete_worker, args=(task_id,), daemon=True).start()

    def _delete_worker(self, task_id):
        try:
            delete_task(task_id)
            Clock.schedule_once(lambda _dt: self.refresh_tasks())
        except Exception as exc:
            Clock.schedule_once(lambda _dt: self.show_error(f"Erro ao excluir: {exc}"))

    def after_write(self):
        self.task_input.text = ""
        self.refresh_tasks()

    def show_error(self, message):
        self.status_label.text = message

    @staticmethod
    def hex_to_rgba(value):
        value = value.lstrip("#")
        return tuple(int(value[i : i + 2], 16) / 255 for i in (0, 2, 4)) + (1,)


if __name__ == "__main__":
    DailyTasksAndroid().run()
