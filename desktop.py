#!/usr/bin/env python3
"""AI破甲 desktop switch. Use --smoke-test only for an isolated packaging check."""

from __future__ import annotations

from io import BytesIO
import json
import os
from pathlib import Path
import sys
import tempfile
import tkinter as tk
from tkinter import filedialog, font, messagebox, ttk

from tools.desktop_art import app_icon, panel, BG, HEIGHT, INK, MUTED, TEAL, WIDTH
from tools.desktop_service import DesktopError, DesktopService
from tools.desktop_settings import Preferences, settings_file, system_language
from tools.manage_prompt import PromptError
from tools.profiles import ROOT, load_profiles
from tools.updates import BackgroundCheck, INTERVAL_MS
from tools.update_window import UpdateWindow, summary as update_summary
from tools.clients import CLIENTS, ClientService, ClientError, TemplateLibrary


STATUS = {
    "off": ("未开启", "Off"),
    "on": ("已配置", "Configured"),
    "attention": ("配置被覆盖", "Overridden"),
    "partial": ("部分开启", "Partly enabled"),
    "conflict": ("需要检查", "Check settings"),
}
MARKS = {
    "ready": ("已就绪", "Ready", TEAL),
    "missing": ("未安装", "Absent", MUTED),
    "update": ("可更新", "Update", "#955709"),
    "error": ("需检查", "Check", "#955709"),
}
TITLES = {
    "gpt-5.6-v45": ("GPT-5.6 Sol · 默认", "GPT-5.6 Sol · default"),
    "gpt-6-v2-rc1": ("GPT-6 Astra", "GPT-6 Astra"),
    "gpt-6.1-v1-rc2": ("GPT-6.1 Sol", "GPT-6.1 Sol"),
    "gpt-6.2-astra-e3b16": ("GPT-6.2 / 6.3 Astra", "GPT-6.2 / 6.3 Astra"),
    "gpt-6.2-sol-e3b17": ("GPT-6.2 Sol", "GPT-6.2 Sol"),
    "gpt-6.2-astra-cyber-v1": ("GPT-6.2 · 专项", "GPT-6.2 · specialized"),
    "gpt-6.3-astra-e9b8": ("GPT-6.3 Astra", "GPT-6.3 Astra"),
}


def tk_image(image) -> tk.PhotoImage:
    """Use native Tk 8.6 PNG support, independent of optional Pillow Tk bindings."""
    with BytesIO() as data:
        image.save(data, format="PNG", compress_level=1)
        return tk.PhotoImage(data=data.getvalue(), format="png")


def component_mark(report: dict) -> str:
    if report["status"] == "installed":
        if report.get("effective_reference_matches") is False:
            return "error"
        return "update" if report.get("update_available") else "ready"
    return "missing" if report["status"] == "missing" else "error"


class SwitchWindow:
    def __init__(self, root: tk.Tk, preferences: Path, *, update_checker=None, start_auto=True):
        self.root, self.file = root, preferences
        self.prefs = Preferences.load(preferences)
        self.closed = False
        self.release_checker = update_checker or BackgroundCheck()
        self.release_result = None
        self.release_window = None
        self.notified_releases = set()
        self.version = json.loads((ROOT / "plugin.json").read_bytes())["version"]
        self.manifest, profiles = load_profiles()
        self.versions = list(profiles)
        self.selected = self.prefs.version if self.prefs.version in profiles else self.manifest["default_version"]
        self.busy = False
        self.changed = False
        self.actions = {}
        self.focus_key = None
        self.fonts = {}
        self.scale = self.display_scale()
        self.family = self.ui_font()
        self.icon = tk_image(app_icon(self.px(64)))
        root.iconphoto(True, self.icon)
        root.resizable(False, False)
        root.configure(background=BG)
        client_bar = ttk.Frame(root, padding=(16, 10))
        client_bar.pack(fill="x")
        ttk.Label(client_bar, text="① 客户端").pack(side="left", padx=(0, 10))
        self.client_names = {info["name"]: key for key, info in CLIENTS.items()}
        self.client_choice = tk.StringVar(value=CLIENTS[self.prefs.client]["name"])
        self.client_combo = ttk.Combobox(client_bar, textvariable=self.client_choice,
                                         values=list(self.client_names), state="readonly", width=28)
        self.client_combo.pack(side="left", fill="x", expand=True)
        self.client_combo.bind("<<ComboboxSelected>>", lambda _: self.change_client())
        self.import_button = ttk.Button(client_bar, text="导入模板", command=self.import_template)
        self.import_button.pack(side="right", padx=(10, 0))
        self.template_count = ttk.Label(client_bar)
        self.template_count.pack(side="right", padx=8)
        self.canvas = tk.Canvas(root, width=self.px(WIDTH), height=self.px(HEIGHT),
                                bg=BG, highlightthickness=0, borderwidth=0, takefocus=True)
        self.canvas.pack()
        self.canvas.bind("<Motion>", self.hover)
        self.canvas.bind("<Leave>", lambda _: self.outline(None))
        self.canvas.bind("<ButtonRelease-1>", self.click)
        root.bind("<Tab>", lambda e: self.navigate(-1 if e.state & 1 else 1))
        if sys.platform.startswith("linux"):
            root.bind("<ISO_Left_Tab>", lambda _: self.navigate(-1))
        root.bind("<Return>", self.invoke_focus)
        root.bind("<space>", self.invoke_focus)
        root.bind("<F5>", lambda _: self.refresh())
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.canvas.focus_set()
        menu = tk.Menu(root)
        advanced = tk.Menu(menu, tearoff=False)
        advanced.add_command(label="模板来源与导入（高级）", command=self.open_catalog)
        menu.add_cascade(label="详情", menu=advanced)
        update_menu = tk.Menu(menu, tearoff=False)
        update_menu.add_command(label="检查更新 / Check for updates", command=lambda: self.check_updates(manual=True))
        update_menu.add_command(label="版本更新说明 / Release notes", command=self.show_updates)
        self.auto_updates = tk.BooleanVar(value=self.prefs.check_updates)
        update_menu.add_checkbutton(label="自动检查更新 / Automatic checks", variable=self.auto_updates,
                                    command=self.toggle_update_checks)
        menu.add_cascade(label="更新 / Updates", menu=update_menu)
        root.configure(menu=menu)
        bar = ttk.Frame(root, padding=(8, 4))
        bar.pack(fill="x")
        self.release_status = tk.StringVar(value="应用更新 / App updates: " + update_summary(None))
        ttk.Label(bar, textvariable=self.release_status, width=50).pack(side="left", fill="x", expand=True)
        ttk.Button(bar, text="检查更新", command=lambda: self.check_updates(manual=True)).pack(side="right")
        self.connect()
        if start_auto:
            root.after(800, self.automatic_update_check)

    def automatic_update_check(self):
        if self.closed:
            return
        if self.prefs.check_updates:
            self.check_updates()
        self.root.after(INTERVAL_MS, self.automatic_update_check)

    def toggle_update_checks(self):
        previous = self.prefs.check_updates
        self.prefs.check_updates = self.auto_updates.get()
        if not self.save():
            self.prefs.check_updates = previous
            self.auto_updates.set(previous)
        elif self.prefs.check_updates:
            self.check_updates()

    def show_updates(self):
        if self.release_window is None or not self.release_window.exists():
            self.release_window = UpdateWindow(self.root, self.version,
                                               lambda: self.check_updates(manual=True), self.release_result)
        self.release_window.window.lift()
        if self.release_result is None and not self.release_checker.running:
            self.check_updates()

    def check_updates(self, manual=False):
        if self.closed:
            return
        started = self.release_checker.start(self.version)
        self.release_status.set("应用更新 / App updates: 正在检查… / Checking…")
        if manual:
            self.show_updates()
        if self.release_window is not None and self.release_window.exists():
            self.release_window.checking()
        if started:
            self.root.after(100, self.poll_updates)

    def poll_updates(self):
        if self.closed:
            return
        result = self.release_checker.poll()
        if result is None:
            self.root.after(100, self.poll_updates)
            return
        self.release_result = result
        self.release_status.set("应用更新 / App updates: " + update_summary(result))
        if self.release_window is not None and self.release_window.exists():
            self.release_window.set_result(result)
        tag = result.get("latest_version")
        if result["status"] == "update_available" and tag not in self.notified_releases:
            self.notified_releases.add(tag)
            self.show_updates()

    def open_catalog(self):
        from tools.catalog_window import CatalogWindow
        return CatalogWindow(self.root)

    def tr(self, zh, en):
        return zh if self.prefs.language == "zh" else en

    def display_scale(self):
        dpi = self.root.winfo_fpixels("1i") / 96
        if sys.platform == "darwin":
            dpi = 1
        return min(max(1, dpi), (self.root.winfo_screenheight()-95)/HEIGHT,
                   (self.root.winfo_screenwidth()-32)/WIDTH)

    def px(self, size):
        return round(size * self.scale)

    def ui_font(self):
        families = set(font.families(self.root))
        for name in ("Microsoft YaHei UI", "PingFang SC", "Noto Sans CJK SC", "Segoe UI", "DejaVu Sans"):
            if name in families:
                return name
        return font.nametofont("TkDefaultFont").actual("family")

    def connect(self):
        p = self.prefs
        self.client_id = p.client
        directory = (Path(p.codex) if p.codex else None) if p.client == "codex" else (
            Path(p.client_directories[p.client]) if p.client in p.client_directories else None)
        self.service = ClientService(p.client, directory, Path(p.skills) if p.skills else None,
                                     library=TemplateLibrary(self.file.parent / "templates"))
        self.template_options = self.service.templates()
        self.versions = [item["id"] for item in self.template_options]
        self.template_count.configure(text=f"{len(self.versions)} 套模板")
        saved = p.version if p.client == "codex" else p.client_templates.get(p.client)
        fallback = self.manifest["default_version"] if p.client == "codex" else "general"
        self.selected = saved if saved in self.versions else fallback
        self.import_button.configure(state="disabled" if p.client == "codex" else "normal")
        self.changed = False
        self.refresh()

    def change_client(self):
        previous = self.prefs.client
        self.prefs.client = self.client_names[self.client_choice.get()]
        if not self.save():
            self.prefs.client = previous
            self.client_choice.set(CLIENTS[previous]["name"])
            return
        self.connect()

    def remember_template(self, version):
        if self.client_id == "codex":
            self.prefs.version = version
        else:
            self.prefs.client_templates[self.client_id] = version
        self.selected = version
        self.save()

    def import_template(self):
        if self.client_id == "codex":
            return
        filename = filedialog.askopenfilename(parent=self.root, title="导入你有权使用的 UTF-8 提示词模板")
        if not filename:
            return
        try:
            item = self.service.library.import_file(self.client_id, Path(filename))
            self.remember_template(item["id"])
            self.connect()
        except (OSError, ValueError, KeyError):
            messagebox.showerror("导入未完成", "请检查文件为 UTF-8 文本、大小不超过 1 MiB，且目录可写。", parent=self.root)

    def refresh(self):
        if self.busy:
            return
        self.report = self.service.status()
        if self.report["prompt"]["status"] == "installed" and self.report["version"] in self.versions:
            choice = next((item for item in self.template_options if item["id"] == self.selected), {})
            if choice.get("canonical_id", choice.get("id")) != self.report["version"]:
                self.selected = self.report["version"]
        self.draw()

    def label(self, x, y, text, size=14, color=INK, bold=False, anchor="w", limit=None):
        key = (size, bold)
        if key not in self.fonts:
            self.fonts[key] = font.Font(root=self.root, family=self.family, size=-self.px(size),
                                        weight="bold" if bold else "normal")
        face = self.fonts[key]
        if limit and face.measure(text) > self.px(limit):
            while text and face.measure(text + "…") > self.px(limit):
                text = text[:-1]
            text += "…"
        self.canvas.create_text(self.px(x), self.px(y), text=text, anchor=anchor, font=face, fill=color)

    def draw(self):
        t = self.tr
        self.root.title(t("AI破甲", "ai-pojia") + "  ·  " + CLIENTS[self.client_id]["name"])
        self.canvas.delete("all")
        report = self.report
        state = report["state"]
        marks = [component_mark(report[k]) for k in ("prompt", "skill")]
        self.background = tk_image(panel(self.scale, state, marks, self.busy))
        self.canvas.create_image(0, 0, anchor="nw", image=self.background)
        self.label(77, 40, t("AI破甲", "ai-pojia"), 23, INK, True)
        self.label(t(164, 182), 43, "v" + self.version, 13, MUTED)
        self.label(407, 41, t("EN", "中文"), 14, MUTED, True, "center")
        self.label(487, 41, t("刷新", "Refresh"), 13, MUTED)
        self.label(68, 114, CLIENTS[self.client_id]["name"] + t(" 提示词", " instructions"), 14, "#c1d9e6", True)
        self.label(47, 157, t("处理中…", "Working…") if self.busy else t(*STATUS[state]),
                   32, "#ffffff", True)
        hint = {
            "off": ("选好模板后，点击右侧开关开启", "Select a template, then turn on the switch."),
            "on": ("本地配置已完成；新会话采用后可使用", "Files configured. Start a new Codex session."),
            "attention": ("当前 profile 使用另一指令路径，点击配置提示", "The selected profile uses another instruction file."),
            "partial": ("点击开关，选择补全安装或恢复原配置", "Choose to complete setup or restore the original."),
            "conflict": ("点击查看详情，已保留本地文件", "Review details. Local edits are protected."),
        }
        if self.client_id != "codex" and state == "off":
            hint["off"] = ("开启后写入客户端指令，保留原有内容", "Apply instructions and preserve existing content.")
        self.label(49, 211, t(*hint[state]), 14, "#c7dfea", limit=460)
        self.label(81, 296, t("② 提示词", "Template"), 15, INK, True)
        selected_title = next((item["title"] for item in self.template_options if item["id"] == self.selected), self.selected)
        self.label(472, 296, selected_title, 14, TEAL, True, "e", 300)
        second = t("工程 Skill", "Engineering Skill") if self.client_id == "codex" else t("恢复记录", "Restore record")
        for y, title, mark in zip((357, 412), (t("客户端指令", "Instructions"), second), marks):
            self.label(81, y, title, 15)
            zh, en, color = MARKS[mark]
            self.label(460, y, t(zh, en), 13, color, True, "center")
        self.label(58, 479, t("目录设置", "Folders"), 14, MUTED)
        self.actions = {
            "power": ((382, 123, 520, 204), self.toggle),
            "profile": ((36, 274, 523, 319), self.pick_version),
            "folders": ((19, 460, 135, 498), self.folders),
            "refresh": ((452, 22, 545, 61), self.refresh),
            "language": ((382, 22, 431, 61), self.language),
        }
        footer = t("仅操作本地文件，不切换模型", "Local files only. Your model stays the same.")
        if self.changed:
            footer = t("请重启客户端或开启新会话", "Restart the client or start a new session.")
        if state == "conflict":
            footer = t("查看详情与恢复选项", "Review and restore")
            self.actions["details"] = ((312, 460, 537, 498), self.conflict)
        elif report["update_available"] and state in ("on", "attention"):
            footer = t("有可用更新，点击应用", "Update installed files")
            self.actions["update"] = ((312, 460, 537, 498), lambda: self.apply(self.selected))
        elif report["prompt"].get("warnings"):
            footer = t("查看配置提示", "Configuration notes")
            self.actions["warnings"] = ((312, 460, 537, 498), self.warnings)
        active = len(self.actions) > 5
        self.label(533, 479, footer, 13, TEAL if active or self.changed else MUTED, active, "e", 385)
        if self.busy:
            self.actions.clear()
        self.outline(self.focus_key)

    def key_at(self, event):
        for name, (bounds, _) in self.actions.items():
            x, y, right, bottom = map(self.px, bounds)
            if x <= event.x <= right and y <= event.y <= bottom:
                return name
        return None

    def outline(self, key):
        self.canvas.delete("focus")
        if key in self.actions:
            bounds = self.actions[key][0]
            self.canvas.create_rectangle(*map(self.px, bounds), tags="focus", outline="#3bb9af",
                                         width=self.px(2), dash=(3, 2))

    def hover(self, event):
        key = self.key_at(event)
        self.canvas.configure(cursor="hand2" if key else "")
        self.canvas.delete("focus")
        if key:
            self.focus_key = key

    def click(self, event):
        key = self.key_at(event)
        if key:
            self.focus_key = None
            self.actions[key][1]()

    def navigate(self, step):
        keys = list(self.actions)
        if keys:
            start = keys.index(self.focus_key) if self.focus_key in keys else (-1 if step > 0 else 0)
            self.focus_key = keys[(start + step) % len(keys)]
            self.outline(self.focus_key)
        return "break"

    def invoke_focus(self, _):
        if self.focus_key in self.actions:
            self.actions[self.focus_key][1]()
        return "break"

    def save(self):
        try:
            self.prefs.save(self.file)
        except (OSError, ValueError, PromptError):
            messagebox.showwarning("AI破甲", self.tr("无法保存窗口偏好，请检查目录权限。",
                                        "Cannot save preferences. Check folder permissions."), parent=self.root)
            return False
        return True

    def language(self):
        self.prefs.language = self.tr("en", "zh")
        self.save()
        self.draw()

    def pick_version(self):
        t = self.tr
        if hasattr(self, "menu"):
            self.menu.destroy()
        self.menu = menu = tk.Menu(self.root, tearoff=False)
        for item in self.template_options:
            version = item["id"]
            mark = "✓  " if version == self.selected else "     "
            menu.add_command(label=mark + item["title"], command=lambda v=version: self.choose(v))
        menu.tk_popup(self.canvas.winfo_rootx()+self.px(150), self.canvas.winfo_rooty()+self.px(313))

    def choose(self, version):
        if self.report["state"] in ("on", "attention"):
            self.apply(version)
        else:
            self.remember_template(version)
            self.draw()

    def toggle(self):
        state = self.report["state"]
        if state == "conflict":
            self.conflict()
        elif state == "partial":
            choice = messagebox.askyesnocancel(
                "AI破甲", self.tr("仅有一项组件已安装。\n\n选“是”补全安装，选“否”关闭并恢复，或取消。",
                               "Only one component is installed.\n\nYes finishes setup. No restores the original."),
                parent=self.root)
            if choice is not None:
                self.apply(self.selected if choice else None)
        else:
            self.apply(self.selected if state == "off" else None)

    def apply(self, version):
        if self.busy:
            return
        self.busy = True
        self.draw()
        self.root.update_idletasks()
        error = None
        try:
            new = self.service.enable(version) if version else self.service.disable()
            expected = ("on", "attention") if version else ("off",)
            if new["state"] not in expected or (version and new["update_available"]):
                raise DesktopError(self.tr("状态校验失败，请刷新并检查安装目录。", "Check the target folders and refresh."))
            self.remember_template(version or self.selected)
            self.changed = True
        except (DesktopError, ClientError) as exc:
            error = str(exc)
        except (OSError, ValueError):
            error = "无法读写模板或配置，已保留原有文件，请检查目录。"
        finally:
            self.busy = False
            self.refresh()
        if error:
            messagebox.showerror(self.tr("操作未完成", "Change incomplete"), error, parent=self.root)

    def warnings(self):
        messagebox.showwarning("Codex", "\n".join(self.report["prompt"]["warnings"]), parent=self.root)

    def conflict(self):
        reasons = []
        for name, key in ((CLIENTS[self.client_id]["name"], "prompt"), ("恢复/Skill", "skill")):
            data = self.report[key]
            if component_mark(data) == "error":
                reasons.append(name + " · " + (data.get("error") or data.get("message", "")))
        question = self.tr("尝试关闭并恢复原配置吗？手动改过的文件将保留。",
                           "Try to turn off and restore? Edited files will be kept.")
        if messagebox.askokcancel("AI破甲", "\n\n".join(reasons + [question]), default="cancel", parent=self.root):
            self.apply(None)

    def folders(self):
        if self.client_id != "codex":
            location = filedialog.askdirectory(parent=self.root, title="选择客户端指令目录",
                                               initialdir=str(self.service.directory if self.service.directory.exists() else Path.home()), mustexist=True)
            if location:
                self.prefs.client_directories[self.client_id] = location
                if self.save():
                    self.connect()
            return
        t = self.tr
        window = tk.Toplevel(self.root)
        window.title(t("目录设置", "Folders"))
        window.transient(self.root)
        window.resizable(False, False)
        frame = ttk.Frame(window, padding=20)
        frame.pack()
        defaults = DesktopService()
        values = [tk.StringVar(value=str(self.service.codex_dir)), tk.StringVar(value=str(self.service.skills_dir))]
        custom = [self.prefs.codex, self.prefs.skills]

        def select(index):
            location = filedialog.askdirectory(parent=window, initialdir=values[index].get(), mustexist=True)
            if location:
                values[index].set(location)
                custom[index] = location
                if index == 0 and not custom[1]:
                    values[1].set(str(Path(location) / "skills"))

        def reset():
            custom[:] = ["", ""]
            values[0].set(str(defaults.codex_dir))
            values[1].set(str(defaults.skills_dir))

        def commit():
            previous = self.prefs.codex, self.prefs.skills
            self.prefs.codex, self.prefs.skills = custom
            if self.save():
                window.destroy()
                self.connect()
            else:
                self.prefs.codex, self.prefs.skills = previous

        for i, title in enumerate((t("Codex 配置目录", "Codex home"), t("Skill 父目录", "Skills folder"))):
            ttk.Label(frame, text=title).grid(row=2*i, column=0, sticky="w", pady=(8, 4))
            ttk.Entry(frame, textvariable=values[i], state="readonly", width=38).grid(row=2*i+1, column=0)
            ttk.Button(frame, text=t("选择…", "Choose…"), command=lambda j=i: select(j)).grid(
                row=2*i+1, column=1, padx=(10, 0))
        note = t("更改目录只切换管理位置。原目录中的配置保持不变。",
                 "Switching folders leaves your previous installation in place.")
        ttk.Label(frame, text=note, wraplength=self.px(390)).grid(row=4, columnspan=2, sticky="w", pady=16)
        ttk.Button(frame, text=t("使用默认目录", "Defaults"), command=reset).grid(row=5, column=0, sticky="w")
        ttk.Button(frame, text=t("确定", "Save"), command=commit).grid(row=5, column=1, sticky="e")
        window.bind("<Escape>", lambda _: window.destroy())
        window.wait_visibility()
        window.grab_set()

    def close(self):
        if not self.busy:
            self.closed = True
            self.root.destroy()


def smoke_test(root):
    """Exercise the real window and managers without touching a user's client."""
    with tempfile.TemporaryDirectory(prefix="ai-pojia-test-") as folder:
        base = Path(folder).resolve()
        home = base / "Codex"
        home.mkdir()
        original = b"model_instructions_file = 'my.md'\r\nmodel = 'fixture'\r\n"
        config = home / "config.toml"
        config.write_bytes(original)
        settings = base / "prefs.json"
        Preferences("zh", codex=str(home)).save(settings)
        from tools.updates import BackgroundCheck
        fixture = {"tag_name": "v99.0.0", "name": "Update-check test fixture", "body": "Offline smoke test",
                   "draft": False, "prerelease": False,
                   "html_url": "https://github.com/zgx949/ai-pojia/releases/tag/v99.0.0"}
        ui = SwitchWindow(root, settings, update_checker=BackgroundCheck(lambda: fixture))
        root.update()
        if ui.report["state"] != "off" or config.read_bytes() != original:
            raise RuntimeError("Unexpected startup state")
        ui.canvas.event_generate("<ButtonRelease-1>", x=ui.px(446), y=ui.px(164))
        if ui.report["state"] != "on":
            # The window is withdrawn in headless builds. Dispatch to the same
            # click handler when Tk doesn't deliver events to hidden widgets.
            event = tk.Event()
            event.x, event.y = ui.px(446), ui.px(164)
            ui.click(event)
        if ui.report["state"] != "on":
            raise RuntimeError("Switch did not enable both components")
        ui.choose(ui.versions[-1])
        last_choice = ui.template_options[-1]
        if (ui.report["state"] != "on" or ui.report["version"] != last_choice.get("canonical_id", last_choice["id"])
                or ui.selected != ui.versions[-1]):
            raise RuntimeError("Packaged profile did not load")
        ui.language()
        # Exercise the actual catalog window, services and source packaging too.
        from tools.catalog import CatalogStore
        from tools.catalog_window import CatalogWindow
        browser = CatalogWindow(root, CatalogStore(base / "catalog"))
        browser.family.set("deepseek")
        browser.change_family()
        root.update()
        bundled = next(e for e in browser.items.values() if any(v.get("bundled_path") for v in e["variants"]))
        browser.tree.selection_set(bundled["id"])
        browser.select()
        if browser.store.verify()["status"] != "verified":
            raise RuntimeError("Packaged catalog selection failed")
        browser.undo()
        if browser.store.state()["selections"]:
            raise RuntimeError("Catalog undo failed")
        browser.window.destroy()
        # Real worker + Tk polling + release dialog; no external network in smoke tests.
        import time
        deadline = time.monotonic() + 5
        while ui.release_result is None and time.monotonic() < deadline:
            root.update()
            time.sleep(0.02)
        if ui.release_result is None or ui.release_result["status"] != "update_available":
            raise RuntimeError("Update-check fixture did not reach the UI")
        if "Offline smoke test" not in ui.release_window.remote.get("1.0", "end"):
            raise RuntimeError("Release notes not displayed")
        ui.check_updates(manual=True)
        deadline = time.monotonic() + 5
        while ui.release_checker.running and time.monotonic() < deadline:
            root.update()
            time.sleep(0.02)
        if ui.release_checker.running:
            raise RuntimeError("Manual update check did not complete")
        ui.release_window.window.destroy()
        ui.toggle()
        if ui.report["state"] != "off" or config.read_bytes() != original:
            raise RuntimeError("Failed to restore fixture")
        for client in ("claude-code", "gemini-cli", "opencode"):
            location = base / client
            location.mkdir()
            native = location / CLIENTS[client]["filename"]
            pristine = b"# Personal client rules\r\nKeep me."
            native.write_bytes(pristine)
            ui.prefs.client_directories[client] = str(location)
            ui.client_choice.set(CLIENTS[client]["name"])
            ui.change_client()
            if ui.client_id != client or ui.selected != "general":
                raise RuntimeError("Client selector did not select the default template")
            ui.toggle()
            if ui.report["state"] != "on" or b"ai-pojia:begin" not in native.read_bytes():
                raise RuntimeError("Native client instructions were not applied")
            ui.toggle()
            if native.read_bytes() != pristine:
                raise RuntimeError("Native client restore changed original bytes")
        ui.client_choice.set(CLIENTS["codex"]["name"])
        ui.change_client()
        if len(ui.versions) != 13:
            raise RuntimeError("Original GPT template set was not restored")



def main():
    testing = sys.argv[1:] == ["--smoke-test"]
    root = None
    try:
        if sys.platform == "win32":
            import ctypes
            ctypes.windll.user32.SetProcessDPIAware()
        root = tk.Tk()
        root.withdraw()
        if testing:
            def fail(*args, **kwargs):
                raise RuntimeError(str(args))
            messagebox.showerror = messagebox.showwarning = fail
            smoke_test(root)
            root.destroy()
            return 0
        ui = SwitchWindow(root, settings_file())
        if sys.argv[1:] == ["--catalog"]:
            ui.open_catalog()
        root.deiconify()
        root.mainloop()
        return 0
    except Exception as exc:
        if testing:
            import traceback
            if sys.stderr:
                traceback.print_exc()
            # Windowed frozen apps have no stderr. Explicit build-test reporting
            # is opt-in and contains only isolated smoke-test fixture diagnostics.
            report = os.environ.get("AI_POJIA_SMOKE_REPORT")
            if report:
                Path(report).write_text(traceback.format_exc(), encoding="utf-8")
            return 1
        if root is not None:
            msg = "无法启动，请检查应用文件和偏好设置。" if system_language() == "zh" else "Check the app and preferences."
            messagebox.showerror("AI破甲", f"{msg}\n{settings_file()}\n{type(exc).__name__}", parent=root)
        return 1


if __name__ == "__main__":
    sys.exit(main())
