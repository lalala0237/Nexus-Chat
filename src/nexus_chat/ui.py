import asyncio
import json
from pathlib import Path

import toga
from toga.style import Pack
from toga.style.pack import COLUMN, ROW

from . import __version__
from .api_client import APIClient
from .updater import UpdateManager

DEFAULT_MODEL = "gpt-3.5-turbo"


class ChatInterface:
    def __init__(self):
        self.app = None
        self.api_client = None
        self.settings_window = None
        self._is_mobile = False
        self._orig_content = None
        self.is_waiting = False

        # 会话管理
        self.sessions = {}
        self.current_session_id = None
        self.session_counter = 0

        self.history_file = Path.home() / ".nexus_chat_history.json"
        self.config_file = Path.home() / ".nexus_chat_config.json"
        self.settings = {
            "api_key": "",
            "base_url": "",
            "model": DEFAULT_MODEL,
        }
        self.update_manager = UpdateManager(__version__)

    # ================= 启动与界面构建 =================
    def startup(self, app):
        self.app = app
        self._is_mobile = toga.platform.current_platform in ("android", "ios")

        # 聊天显示区域
        self.chat_display = toga.MultilineTextInput(
            readonly=True,
            style=Pack(flex=1, margin=15, background_color="#f9f9f9"),
        )

        # 消息输入区域（TextInput + on_confirm 实现回车发送）
        self.message_input = toga.TextInput(
            placeholder="Type your message here...",
            on_confirm=self.on_send_requested,
            style=Pack(flex=1, margin=(5, 5, 15, 5)),
        )

        self.send_button = toga.Button(
            "Send",
            on_press=self.on_send_requested,
            style=Pack(
                width=80,
                margin=(5, 5, 15, 5),
                background_color="#007AFF",
                color="white",
            ),
        )

        self.settings_button = toga.Button(
            "⚙️ Settings",
            on_press=self.open_settings,
            style=Pack(margin=(15, 5, 5, 5)),
        )

        self.new_chat_button = toga.Button(
            "➕ New Chat",
            on_press=self.create_new_session,
            style=Pack(margin=(15, 5, 5, 5)),
        )

        top_button_box = toga.Box(
            children=[self.settings_button, self.new_chat_button],
            style=Pack(direction=ROW, margin=(15, 5, 5, 5)),
        )

        input_send_box = toga.Box(
            children=[self.message_input, self.send_button],
            style=Pack(direction=ROW, margin=(0, 0, 0, 0)),
        )

        main_box = toga.Box(
            children=[self.chat_display, top_button_box, input_send_box],
            style=Pack(direction=COLUMN, flex=1),
        )

        self.load_config()
        self.load_history()
        if self.current_session_id not in self.sessions:
            self.create_new_session(None)

        return main_box

    # ================= 配置持久化 =================
    def load_config(self):
        data = {}
        if self.config_file.exists():
            try:
                raw = json.loads(self.config_file.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    data = raw
            except Exception as e:
                print(f"加载配置失败: {e}")

        self.settings["api_key"] = str(data.get("api_key", "") or "")
        self.settings["base_url"] = str(data.get("base_url", "") or "")
        self.settings["model"] = str(data.get("model", "") or DEFAULT_MODEL)

        if self.settings["api_key"] and self.settings["base_url"]:
            self.api_client = APIClient(
                api_key=self.settings["api_key"],
                base_url=self.settings["base_url"],
                model=self.settings["model"],
            )

    def save_config(self):
        try:
            self.config_file.write_text(
                json.dumps(self.settings, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            try:
                # 仅 POSIX 真正生效；Windows 上失败忽略
                self.config_file.chmod(0o600)
            except OSError:
                pass
        except Exception as e:
            print(f"保存配置失败: {e}")

    # ================= 设置窗口逻辑 =================
    def open_settings(self, widget=None, **kwargs):
        self._is_mobile = toga.platform.current_platform in ("android", "ios")

        if self.settings_window is not None:
            if self._is_mobile:
                self.app.main_window.content = self.settings_window
            else:
                self.settings_window.show()
            self.settings_button.enabled = False
            return

        if self._is_mobile:
            self._orig_content = self.app.main_window.content
            self.settings_window = toga.Box(
                style=Pack(direction=COLUMN, background_color="white", flex=1)
            )
        else:
            self.settings_window = toga.Window(
                title="Nexus AI Settings",
                size=(450, 600),
            )
            self.settings_window.on_close = self._on_settings_window_closed

        # --- API 配置区 ---
        self.api_key_input = toga.PasswordInput(
            value=self.settings.get("api_key", ""),
            placeholder="Enter your API Key...",
            style=Pack(flex=1, margin=(0, 0, 10, 0)),
        )
        self.api_url_input = toga.TextInput(
            value=self.settings.get("base_url", ""),
            placeholder="Enter API Base URL...",
            style=Pack(flex=1, margin=(0, 0, 10, 0)),
        )
        self.model_input = toga.TextInput(
            value=self.settings.get("model", DEFAULT_MODEL),
            placeholder="Enter model name (e.g., gpt-3.5-turbo)...",
            style=Pack(flex=1, margin=(0, 0, 10, 0)),
        )
        self.settings_message = toga.Label("", style=Pack(margin=(0, 0, 5, 0)))
        apply_button = toga.Button(
            "Apply Settings",
            on_press=self.apply_settings,
            style=Pack(margin=(10, 0, 0, 0)),
        )

        # --- 数据管理区 ---
        clear_button = toga.Button(
            "🗑️ Clear Current Chat",
            on_press=self.clear_current_chat,
            style=Pack(
                margin=(20, 0, 10, 0),
                background_color="#f44336",
                color="white",
            ),
        )
        delete_box = toga.Box(style=Pack(direction=ROW, margin=(10, 0, 0, 0)))
        self.session_selection = toga.Selection(
            style=Pack(flex=1, margin=(0, 5, 0, 0))
        )
        self.update_session_selection()
        delete_button = toga.Button(
            "Delete Session",
            on_press=self.delete_selected_session,
            style=Pack(
                margin=(0, 0, 0, 0),
                background_color="#d32f2f",
                color="white",
            ),
        )
        delete_box.add(self.session_selection)
        delete_box.add(delete_button)

        # --- 版本与更新区 ---
        self.version_display = toga.MultilineTextInput(
            readonly=True,
            placeholder='Click "Check for Updates" to see version history.',
            style=Pack(flex=1, margin=(20, 0, 10, 0), height=120),
        )
        check_update_button = toga.Button(
            "📜 Check for Updates",
            on_press=self.check_for_updates,
            style=Pack(margin=(10, 0, 0, 0)),
        )
        version_box = toga.Box(
            children=[check_update_button, self.version_display],
            style=Pack(direction=COLUMN, margin=(10, 0, 0, 0)),
        )

        close_button = toga.Button(
            "Close Window",
            on_press=self.close_settings,
            style=Pack(margin=(20, 0, 20, 0)),
        )

        settings_box = toga.Box(
            children=[
                self.api_key_input,
                self.api_url_input,
                self.model_input,
                self.settings_message,
                apply_button,
                clear_button,
                delete_box,
                version_box,
                close_button,
            ],
            style=Pack(direction=COLUMN, margin=15),
        )

        if self._is_mobile:
            scroll_view = toga.ScrollContainer(
                content=settings_box, style=Pack(flex=1)
            )
            self.settings_window.add(scroll_view)
            self.app.main_window.content = self.settings_window
        else:
            self.settings_window.content = settings_box
            self.settings_window.show()

        self.settings_button.enabled = False

    def _on_settings_window_closed(self, window, **kwargs):
        if self.settings_window is window:
            self.settings_window = None
        self.settings_button.enabled = True

    def _close_settings_window(self):
        window = self.settings_window
        self.settings_window = None
        self.settings_button.enabled = True

        if window is None:
            return

        if self._is_mobile:
            if self._orig_content is not None:
                self.app.main_window.content = self._orig_content
                self._orig_content = None
        else:
            window.close()

    def close_settings(self, widget=None, **kwargs):
        self._close_settings_window()

    def apply_settings(self, widget=None, **kwargs):
        api_key = self.api_key_input.value.strip().strip("'\"")
        api_url = self.api_url_input.value.strip().strip("'\"")
        model_name = self.model_input.value.strip() or DEFAULT_MODEL

        if not api_key or not api_url:
            self.settings_message.value = "Please enter both API Key and Base URL."
            return

        api_url = api_url.rstrip("/")
        old_client = self.api_client

        self.settings.update(
            api_key=api_key,
            base_url=api_url,
            model=model_name,
        )
        self.save_config()
        self.api_client = APIClient(
            api_key=api_key,
            base_url=api_url,
            model=model_name,
        )

        if old_client is not None:
            try:
                asyncio.ensure_future(old_client.close())
            except Exception:
                pass

        self.chat_display.value += (
            f"--- System: API Settings Applied Successfully! ---\n"
            f"URL: {api_url}\nModel: {model_name}\n\n"
        )
        self.save_history()
        self._close_settings_window()

    # ================= 更新检查 =================
    async def fetch_version_history(self):
        try:
            return {"history": await self.update_manager.fetch_version_history()}
        except Exception as e:
            return {"error": f"检查更新失败: [{type(e).__name__}] {e}"}

    def check_for_updates(self, widget, **kwargs):
        widget.enabled = False
        self.version_display.value = "Checking for updates...\n"

        async def run():
            try:
                status = await self.update_manager.check_for_updates()
                entries = await self.update_manager.fetch_version_history()

                lines = []
                if status.get("warning"):
                    lines.append(f"Warning: {status['warning']}")
                if status.get("has_update"):
                    lines.append(
                        f"New version available: {status.get('new_version')}"
                    )
                    lines.append(
                        f"Current version: {self.update_manager.current_version}"
                    )
                    if status.get("release_notes"):
                        lines.append(f"Notes: {status['release_notes']}")
                    if status.get("download_url"):
                        lines.append(f"Download: {status['download_url']}")
                else:
                    lines.append(
                        f"You are up to date (version "
                        f"{self.update_manager.current_version})."
                    )

                lines.append("")
                lines.append("=== Version History ===")
                for entry in entries:
                    version = entry.get("version", "?")
                    date = entry.get(
                        "release_date", entry.get("date", "N/A")
                    )
                    prerelease = " (prerelease)" if entry.get("is_prerelease") else ""
                    lines.append(f"--- {version}{prerelease} ---")
                    lines.append(f"Date: {date}")
                    notes = entry.get("notes") or entry.get("release_notes")
                    if notes:
                        lines.append(f"Notes: {notes}")
                    lines.append("")

                self.version_display.value = "\n".join(lines).strip() + "\n"
            except Exception as e:
                self.version_display.value = (
                    f"检查更新失败: [{type(e).__name__}] {e}"
                )
            finally:
                widget.enabled = True

        asyncio.ensure_future(run())

    # ================= 数据管理逻辑 =================
    def update_session_selection(self):
        if not hasattr(self, "session_selection") or self.session_selection is None:
            return

        items = [
            f"{sid} ({data['name']})"
            for sid, data in self.sessions.items()
        ]
        if not items:
            self.session_selection.items = ["No sessions available"]
            self.session_selection.value = "No sessions available"
            return

        self.session_selection.items = items
        if self.current_session_id in self.sessions:
            current = (
                f"{self.current_session_id} "
                f"({self.sessions[self.current_session_id]['name']})"
            )
            self.session_selection.value = current if current in items else items[0]
        else:
            self.session_selection.value = items[0]

    def clear_current_chat(self, widget=None, **kwargs):
        if self.current_session_id and self.current_session_id in self.sessions:
            self.chat_display.value = ""
            self.sessions[self.current_session_id]["history"] = ""
            self.sessions[self.current_session_id]["messages"] = []
            self.save_history()

    def _delete_session(self, session_id):
        if session_id not in self.sessions:
            return

        del self.sessions[session_id]
        if self.current_session_id == session_id:
            if self.sessions:
                self.switch_session(next(iter(self.sessions)))
            else:
                self.create_new_session(None)

        self.save_history()
        self.update_session_selection()

    def delete_selected_session(self, widget=None, **kwargs):
        selected = self.session_selection.value
        if not selected or selected == "No sessions available":
            self.settings_message.value = "No session selected."
            return

        session_id = selected.split(" (", 1)[0]

        if self._is_mobile:
            # 移动端 Toga 不支持独立窗口；直接删除并通过设置页提示
            self._delete_session(session_id)
            self.settings_message.value = f"Deleted session {session_id}."
            return

        confirm = toga.Window(title="Confirm Delete", size=(320, 160))
        confirm_label = toga.Label(
            f"Are you sure you want to delete '{session_id}'?",
            style=Pack(margin=10),
        )

        def do_delete(w):
            self._delete_session(session_id)
            confirm.close()

        def cancel_delete(w):
            confirm.close()

        btn_box = toga.Box(style=Pack(direction=ROW, margin=10))
        yes_btn = toga.Button(
            "Yes, Delete",
            on_press=do_delete,
            style=Pack(
                flex=1,
                margin=5,
                background_color="#d32f2f",
                color="white",
            ),
        )
        no_btn = toga.Button("Cancel", on_press=cancel_delete, style=Pack(flex=1, margin=5))
        btn_box.add(yes_btn)
        btn_box.add(no_btn)

        confirm.content = toga.Box(
            children=[confirm_label, btn_box],
            style=Pack(direction=COLUMN),
        )
        confirm.show()

    # ================= 会话管理逻辑 =================
    def create_new_session(self, widget=None):
        self.session_counter += 1
        session_id = f"session_{self.session_counter}"
        while session_id in self.sessions:
            self.session_counter += 1
            session_id = f"session_{self.session_counter}"

        self.sessions[session_id] = {
            "name": f"Chat {self.session_counter}",
            "history": "",
            "messages": [],
        }
        self.switch_session(session_id)
        self.save_history()
        self.update_session_selection()

    def switch_session(self, session_id):
        if session_id not in self.sessions:
            return

        if self.current_session_id and self.current_session_id in self.sessions:
            self.sessions[self.current_session_id]["history"] = (
                self.chat_display.value
            )

        self.current_session_id = session_id
        self.chat_display.value = self.sessions[session_id].get("history", "")

    # ================= 历史记录保存与加载 =================
    def save_history(self):
        try:
            if self.current_session_id and self.current_session_id in self.sessions:
                self.sessions[self.current_session_id]["history"] = (
                    self.chat_display.value
                )
            payload = {
                "sessions": self.sessions,
                "current_session_id": self.current_session_id,
                "session_counter": self.session_counter,
            }
            self.history_file.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception as e:
            print(f"保存历史记录失败: {e}")

    def load_history(self):
        data = {}
        if self.history_file.exists():
            try:
                raw = json.loads(self.history_file.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    data = raw
            except Exception as e:
                print(f"加载历史记录失败: {e}")

        sessions = data.get("sessions", {})
        if not isinstance(sessions, dict):
            sessions = {}

        self.sessions = {}
        for sid, session in sessions.items():
            if not isinstance(session, dict):
                continue
            session.setdefault("name", str(sid))
            session.setdefault("history", "")
            session.setdefault("messages", [])
            self.sessions[sid] = session

        self.current_session_id = data.get("current_session_id")
        if self.current_session_id not in self.sessions:
            self.current_session_id = None

        try:
            self.session_counter = int(data.get("session_counter", 0) or 0)
        except (TypeError, ValueError):
            self.session_counter = 0

        if self.current_session_id:
            self.chat_display.value = self.sessions[self.current_session_id].get(
                "history", ""
            )

    # ================= 消息发送逻辑 =================
    def on_send_requested(self, widget=None, **kwargs):
        if not self.is_waiting:
            asyncio.ensure_future(self.send_message())

    async def send_message(self):
        if self.is_waiting:
            return
        if self.api_client is None:
            self.chat_display.value += (
                "--- System: Please apply API settings first! ---\n\n"
            )
            return

        prompt = self.message_input.value.strip()
        if not prompt:
            return

        self.is_waiting = True
        self.send_button.enabled = False
        self.message_input.value = ""
        self.chat_display.value += f"You: {prompt}\n\n"

        session = self.sessions.get(self.current_session_id)
        history = list(session.get("messages", [])) if session else []

        try:
            response = await self.api_client.send_message(prompt, history=history)
        except Exception as e:
            self.chat_display.value += f"--- Error: {e} ---\n\n"
            # 失败时把用户输入放回输入框，方便重试
            if not self.message_input.value:
                self.message_input.value = prompt
        else:
            self.chat_display.value += f"Bot: {response}\n\n"
            if session is not None:
                session.setdefault("messages", []).extend(
                    [
                        {"role": "user", "content": prompt},
                        {"role": "assistant", "content": response},
                    ]
                )
        finally:
            self.is_waiting = False
            self.send_button.enabled = True
            self.save_history()
