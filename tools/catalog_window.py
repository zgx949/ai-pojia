"""Native catalog browser; all writes use the same offline service as the CLI."""
from __future__ import annotations

import json
from pathlib import Path
import re
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from urllib.parse import urlsplit
import webbrowser

from .catalog import CatalogError, CatalogStore, FAMILIES


def safe_source_url(url: str) -> str:
    """Only open pinned GitHub blob URLs; reject lookalike hosts and extra parameters."""
    parsed = urlsplit(url)
    if (parsed.scheme != "https" or parsed.netloc != "github.com"
            or parsed.query or parsed.fragment
            or not re.fullmatch(r"/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/blob/[0-9a-f]{40}/.+", parsed.path)):
        raise CatalogError("Invalid source URL")
    return url


class CatalogWindow:
    def __init__(self, parent, store=None):
        self.store = store or CatalogStore()
        self.window = window = tk.Toplevel(parent)
        window.title("AI破甲 · 模板来源（高级） / Template sources")
        window.geometry("1000x660")
        window.minsize(800, 560)
        frame = ttk.Frame(window, padding=16)
        frame.pack(fill="both", expand=True)
        top = ttk.Frame(frame)
        top.pack(fill="x")
        self.family = tk.StringVar(value="gpt")
        self.model = tk.StringVar()
        ttk.Label(top, text="模型分类 / Family").pack(side="left")
        family = ttk.Combobox(top, textvariable=self.family, values=FAMILIES, state="readonly", width=12)
        family.pack(side="left", padx=8)
        family.bind("<<ComboboxSelected>>", lambda _: self.change_family())
        self.models = ttk.Combobox(top, textvariable=self.model, state="readonly", width=28)
        self.models.pack(side="left", padx=8)
        self.models.bind("<<ComboboxSelected>>", lambda _: self.refresh())
        ttk.Button(top, text="刷新 / Refresh", command=self.refresh).pack(side="right")
        self.current = tk.StringVar()
        ttk.Label(frame, textvariable=self.current, wraplength=940).pack(fill="x", pady=10)
        self.tree = ttk.Treeview(frame, columns=("title", "availability", "compatibility"), show="headings", height=8)
        for key, title, width in (("title", "提示词 / Prompt", 420), ("availability", "内容状态 / Availability", 140),
                                  ("compatibility", "适配依据 / Compatibility", 260)):
            self.tree.heading(key, text=title)
            self.tree.column(key, width=width)
        self.tree.pack(fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", lambda _: self.details())
        self.text = tk.Text(frame, height=10, wrap="word", state="disabled")
        self.text.pack(fill="both", expand=True, pady=10)
        buttons = ttk.Frame(frame)
        buttons.pack(fill="x")
        for title, command in (("选择 / 切换", self.select), ("导入授权副本", self.import_file),
                               ("导出 + 来源", self.export), ("打开固定来源", self.open_source),
                               ("恢复上一选择", self.undo)):
            ttk.Button(buttons, text=title, command=lambda f=command: self.run(f)).pack(side="left", padx=(0, 8))
        ttk.Label(frame, wraplength=940, text=(
            "仅管理提示词；不切换远端模型、不写客户端配置、不自动调用 API。reference-only 需要先导入授权副本。\n"
            "family-transfer-unverified 表示跨版本候选，不代表最新模型实测有效。日期核对：" + self.store.catalog["checked_at"]
        )).pack(fill="x", pady=(12, 0))
        window.bind("<Escape>", lambda _: window.destroy())
        self.change_family()

    def run(self, callback):
        try:
            callback()
        except (CatalogError, OSError, ValueError, KeyError):
            messagebox.showerror("AI破甲", "操作未完成：请检查所选条目、授权文件摘要、导出文件是否已存在或目录权限。", parent=self.window)

    def change_family(self):
        ids = [key for key, model in self.store.catalog["models"].items() if model["family"] == self.family.get()]
        self.models.configure(values=ids)
        self.model.set(ids[0])
        self.refresh()

    def refresh(self):
        result = self.store.listing(self.family.get(), self.model.get())
        self.items = {e["id"]: e for e in result["entries"]}
        self.tree.delete(*self.tree.get_children())
        for key, item in self.items.items():
            self.tree.insert("", "end", iid=key, values=(item["title"], item["availability"], ", ".join(item["compatibility"])))
        active = result["selections"].get(self.family.get())
        self.current.set("当前选择 / Selected: " + (json.dumps(active, ensure_ascii=False) if active else "未选择 / None"))
        if self.items:
            self.tree.selection_set(next(iter(self.items)))
        else:
            self.display("该当前模型尚无匹配上游提示词。不会拿旧版文件改名充当新版。\nNo matching source for this current model.")

    def display(self, text):
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.insert("end", text)
        self.text.configure(state="disabled")

    def key(self):
        selected = self.tree.selection()
        if not selected:
            raise CatalogError("Select a prompt")
        return selected[0]

    def details(self):
        selected = self.tree.selection()
        if not selected:
            return
        item = self.items[selected[0]]
        lines = ["ID: " + item["id"], "归一化 SHA-256: " + item["normalized_sha256"]]
        for origin in item["origins"]:
            source = self.store.catalog["sources"][origin["source"]]
            lines.extend(["", origin["url"], "提交 / Commit: " + source["commit"],
                          "提交时间 / Date: " + source["committed_at"], "许可 / License: " + source["license"],
                          "上游标签 / Label: " + origin["upstream_label"]])
        self.display("\n".join(lines))

    def select(self):
        self.store.select(self.key(), self.model.get())
        self.refresh()

    def import_file(self):
        key = self.key()
        filename = filedialog.askopenfilename(parent=self.window, title="选择已获授权、与固定版本逐字节相同的 UTF-8 文件")
        if filename and messagebox.askyesno("授权确认 / Authorization", "确认你有权使用此本地副本？\n这不会赋予第三方内容新的许可证。", parent=self.window):
            self.store.import_file(key, Path(filename), authorized=True)
            self.refresh()

    def export(self):
        key = self.key()
        filename = filedialog.asksaveasfilename(parent=self.window, initialfile=key + ".md", defaultextension=".md")
        if filename:
            self.store.export(key, Path(filename))

    def open_source(self):
        origin = self.items[self.key()]["origins"][0]
        # Only reviewed, pinned GitHub URLs from the bundled manifest.
        webbrowser.open(safe_source_url(origin["url"]))

    def undo(self):
        self.store.undo(self.family.get())
        self.refresh()
