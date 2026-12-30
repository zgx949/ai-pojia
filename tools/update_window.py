"""Plain-text release notes and explicit links; no remote HTML rendering."""
import tkinter as tk
from tkinter import ttk
from tkinter.scrolledtext import ScrolledText
import webbrowser

from . import updates


def summary(result):
    if result is None:
        return "尚未检查 / Not checked"
    latest = result.get("latest_version") or "—"
    return {
        "update_available": "发现新版本 / Update available: " + latest,
        "up_to_date": "已是最新正式版 / Up to date: " + latest,
        "ahead": "本地版本领先正式版 / Local build is newer than: " + latest,
        "no_release": "未找到公开正式发布 / No public stable release",
        "unavailable": "暂时无法检查 / Check unavailable",
    }[result["status"]]


class UpdateWindow:
    def __init__(self, parent, current, on_check, result=None):
        self.result = result
        self.window = window = tk.Toplevel(parent)
        window.title("AI破甲 · 版本更新 / Releases")
        window.geometry("760x560")
        window.minsize(600, 400)
        frame = ttk.Frame(window, padding=16)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="当前版本 / Current: v" + current).pack(anchor="w")
        self.status = tk.StringVar()
        ttk.Label(frame, textvariable=self.status, wraplength=700).pack(fill="x", pady=8)
        tabs = ttk.Notebook(frame)
        tabs.pack(fill="both", expand=True)
        self.remote = ScrolledText(tabs, wrap="word", state="disabled")
        local = ScrolledText(tabs, wrap="word")
        local.insert("1.0", updates.local_notes())
        local.configure(state="disabled")
        tabs.add(self.remote, text="线上最新版本 / Latest release")
        tabs.add(local, text="本地更新日志 / Local changelog")
        buttons = ttk.Frame(frame)
        buttons.pack(fill="x", pady=(12, 0))
        ttk.Button(buttons, text="检查更新 / Check", command=on_check).pack(side="left")
        ttk.Button(buttons, text="前往发布页 / Release", command=self.open_release).pack(side="left", padx=8)
        ttk.Button(buttons, text="历史版本 / All releases",
                   command=lambda: webbrowser.open(updates.RELEASES_URL)).pack(side="left")
        ttk.Label(frame, text="仅检查和显示说明；不会自动下载或覆盖程序。\nMetadata only; no automatic download or installation.").pack(anchor="w", pady=(8, 0))
        window.bind("<Escape>", lambda _: window.destroy())
        self.set_result(result)

    def exists(self):
        return bool(self.window.winfo_exists())

    def set_result(self, result):
        self.result = result
        self.status.set(summary(result))
        if result is None:
            text = "正在检查或尚未检查。可点击“检查更新”。\nChecking or not checked yet. Use Check."
        elif result["status"] in ("unavailable", "no_release"):
            explanations = {
                "rate_limited": "GitHub 请求额度暂时受限。请稍后手动重试，或打开发布页查看。",
                "timeout": "网络请求超时，可稍后重试。",
                "network_error": "无法连接 GitHub，请检查网络或代理。",
                "no_release": "仓库尚无可读取的公开正式 Release；不代表本地已是最新版。",
                "http_error": "GitHub 返回错误，请稍后重试。",
                "invalid_response": "无法验证发布信息；未采用该响应。",
            }
            text = explanations.get(result.get("error_kind"), "暂时无法检查。")
            text += "\n\n检查时间 / Checked: " + result["checked_at"]
        else:
            text = (result["release_name"] + "\n" + result["latest_version"]
                    + "\n发布时间 / Published: " + result["published_at"]
                    + "\n检查时间 / Checked: " + result["checked_at"]
                    + "\n\n" + (result["release_notes"] or "本次发布未提供更新说明。 / No release notes supplied."))
        self.remote.configure(state="normal")
        self.remote.delete("1.0", "end")
        self.remote.insert("1.0", text)
        self.remote.configure(state="disabled")

    def checking(self):
        self.status.set("正在检查… / Checking…")

    def open_release(self):
        # Reconstruct the fixed repository URL; never trust note contents as a link.
        tag = self.result.get("latest_version") if self.result else None
        url = updates.release_url(tag) if tag else updates.RELEASES_URL
        webbrowser.open(url)
