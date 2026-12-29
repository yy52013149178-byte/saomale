#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""扫码了 电脑版 (Windows) — 本地刷题，不联网，数据与手机版不互通。
导入 PDF / Word(.docx) / TXT，自动按题号切题，星级标记，左/右方向键翻题。
"""
import json
import os
import re
import sys
import zipfile
import xml.etree.ElementTree as ET
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

APP_NAME = "扫码了"
VERSION = "1.0"

def data_path():
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    folder = os.path.join(base, "Saomale")
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, "data.json")

# ---------- 解析切题（与手机版同一套规则） ----------

def extract_text(path):
    ext = os.path.splitext(path)[1].lower()
    if ext == ".pdf":
        from pypdf import PdfReader
        reader = PdfReader(path)
        parts = [(p.extract_text() or "") for p in reader.pages]
        text = "\n".join(parts)
        if not text.strip():
            raise ValueError("没有从 PDF 里提取到文字，扫描版 PDF 请换文字版文件。")
        return text
    if ext == ".docx":
        with zipfile.ZipFile(path) as z:
            xml = z.read("word/document.xml").decode("utf-8")
        xml = xml.replace("</w:p>", "\n").replace("<w:br/>", "\n").replace("<w:tab/>", "\t")
        text = re.sub(r"<[^>]+>", "", xml)
        return (text.replace("&lt;", "<").replace("&gt;", ">")
                    .replace("&quot;", '"').replace("&apos;", "'").replace("&amp;", "&"))
    if ext in (".txt", ".text", ".md"):
        raw = open(path, "rb").read()
        for enc in ("utf-8-sig", "utf-16", "gb18030"):
            try:
                return raw.decode(enc)
            except UnicodeDecodeError:
                continue
        raise ValueError("文本文件编码无法识别。")
    raise ValueError(f"不支持 {ext} 文件，请选择 PDF、Word(.docx) 或 TXT 文件。")

QUESTION_START = re.compile(
    r"^\s*(?:第\s*\d+\s*题\s*[:：.、)]?|[(（]\s*\d+\s*[)）]|\d+\s*[.、)）:：]|[一二三四五六七八九十]+\s*[、.])\s*")
ANSWER_MARK = re.compile(r"(?:【\s*(?:答案|解析)\s*】|(?:答案|解析|参考答案)\s*[:：])")

def split_questions(text):
    lines = [ln.rstrip() for ln in text.replace("\r\n", "\n").split("\n")]
    chunks, current = [], None
    for ln in lines:
        if QUESTION_START.match(ln) and ln.strip():
            if current:
                chunks.append(current)
            current = [QUESTION_START.sub("", ln, count=1)]
        elif current is not None:
            current.append(ln)
    if current:
        chunks.append(current)
    questions = []
    for chunk in chunks:
        body = "\n".join(chunk).strip()
        if not body:
            continue
        m = ANSWER_MARK.search(body)
        if m:
            stem = body[:m.start()].strip()
            answer = body[m.start():].strip()
        else:
            stem, answer = body, ""
        if stem:
            questions.append({"stem": stem, "answer": answer, "stars": 0})
    return questions

# ---------- 数据 ----------

class Store:
    def __init__(self):
        self.path = data_path()
        self.banks = []          # [{"name": str, "questions": [...]}]
        self.current = 0
        self.always_show = False
        self.load()
        if not self.banks:
            self.banks = [{"name": "示例题库", "questions": [
                {"stem": "欢迎使用扫码了电脑版。\n点上方「导入题库」选择 PDF / Word / TXT 文件即可开始。",
                 "answer": "答案：点星星标记掌握程度，→ 或空格 下一题，← 上一题。", "stars": 0},
                {"stem": "示例题：1 + 1 = ?\nA. 1   B. 2   C. 3",
                 "answer": "答案：B\n解析：基础加法。", "stars": 0},
            ]}]
            self.save()

    def load(self):
        try:
            d = json.load(open(self.path, encoding="utf-8"))
            self.banks = d.get("banks", [])
            self.current = d.get("current", 0)
            self.always_show = d.get("always_show", False)
        except Exception:
            pass

    def save(self):
        json.dump({"banks": self.banks, "current": self.current,
                   "always_show": self.always_show},
                  open(self.path, "w", encoding="utf-8"), ensure_ascii=False)

    @property
    def bank(self):
        return self.banks[min(self.current, len(self.banks) - 1)]

# ---------- 界面 ----------

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"{APP_NAME} 电脑版 v{VERSION}")
        self.geometry("900x640")
        self.minsize(720, 520)
        self.store = Store()
        self.index = 0
        self.filter_stars = None   # None=全部, 0=已会, 1/2/3
        self.show_answer = False
        self._build()
        self.refresh()
        self.bind("<Right>", lambda e: self.move(1))
        self.bind("<space>", lambda e: self.move(1))
        self.bind("<Left>", lambda e: self.move(-1))

    def _build(self):
        top = ttk.Frame(self, padding=10)
        top.pack(fill="x")
        ttk.Label(top, text="题库：").pack(side="left")
        self.bank_box = ttk.Combobox(top, state="readonly", width=28)
        self.bank_box.pack(side="left", padx=4)
        self.bank_box.bind("<<ComboboxSelected>>", self.on_bank_change)
        ttk.Button(top, text="导入题库", command=self.import_file).pack(side="left", padx=4)
        ttk.Button(top, text="重命名", command=self.rename_bank).pack(side="left", padx=2)
        ttk.Button(top, text="删除题库", command=self.delete_bank).pack(side="left", padx=2)
        self.always_var = tk.BooleanVar(value=self.store.always_show)
        ttk.Checkbutton(top, text="一直显示答案解析", variable=self.always_var,
                        command=self.on_always).pack(side="right")

        filt = ttk.Frame(self, padding=(10, 0))
        filt.pack(fill="x")
        ttk.Label(filt, text="复习范围：").pack(side="left")
        self.filter_btns = {}
        for label, val in [("全部", None), ("已会", 0), ("一星", 1), ("二星", 2), ("三星", 3)]:
            b = ttk.Button(filt, text=label, command=lambda v=val: self.set_filter(v))
            b.pack(side="left", padx=2)
            self.filter_btns[val] = b
        self.count_label = ttk.Label(filt, text="")
        self.count_label.pack(side="right")

        card = ttk.Frame(self, padding=16)
        card.pack(fill="both", expand=True, padx=12, pady=10)
        self.pos_label = ttk.Label(card, text="", font=("Microsoft YaHei", 11, "bold"))
        self.pos_label.pack(anchor="w")
        self.stem = tk.Text(card, wrap="word", font=("Microsoft YaHei", 14),
                            height=10, relief="flat", bg="#f7f7fa")
        self.stem.pack(fill="both", expand=True, pady=8)
        self.stem.config(state="disabled")
        self.answer = tk.Text(card, wrap="word", font=("Microsoft YaHei", 12),
                              height=5, relief="flat", bg="#eef6ee")
        self.answer.pack(fill="x", pady=4)
        self.answer.config(state="disabled")

        bottom = ttk.Frame(self, padding=10)
        bottom.pack(fill="x")
        ttk.Button(bottom, text="← 上一题", command=lambda: self.move(-1)).pack(side="left", padx=4)
        self.star_btns = []
        for i in range(1, 4):
            b = tk.Button(bottom, text="☆", font=("Microsoft YaHei", 18),
                          command=lambda n=i: self.set_stars(n))
            b.pack(side="left", padx=2)
            self.star_btns.append(b)
        ttk.Button(bottom, text="显示答案解析", command=self.toggle_answer).pack(side="left", padx=10)
        ttk.Button(bottom, text="下一题 →", command=lambda: self.move(1)).pack(side="right", padx=4)

    # ----- 数据视图 -----
    def visible(self):
        qs = self.store.bank["questions"]
        if self.filter_stars is None:
            return list(range(len(qs)))
        return [i for i, q in enumerate(qs) if q["stars"] == self.filter_stars]

    def refresh(self):
        names = [b["name"] for b in self.store.banks]
        self.bank_box["values"] = names
        self.bank_box.current(self.store.current)
        qs = self.store.bank["questions"]
        counts = [sum(1 for q in qs if q["stars"] == s) for s in range(4)]
        self.count_label.config(
            text=f"共 {len(qs)} 题 · 已会 {counts[0]} · 一星 {counts[1]} · 二星 {counts[2]} · 三星 {counts[3]}")
        vis = self.visible()
        if not vis:
            self.pos_label.config(text="这个范围里还没有题")
            self._set_text(self.stem, "给题目点星星后，就能在这里按星级集中复习。")
            self._set_text(self.answer, "")
            return
        self.index = max(0, min(self.index, len(vis) - 1))
        q = qs[vis[self.index]]
        self.pos_label.config(text=f"第 {self.index + 1} / {len(vis)} 题")
        self._set_text(self.stem, q["stem"])
        show = self.show_answer or self.store.always_show
        self._set_text(self.answer, q["answer"] if show else "（答案已隐藏，点「显示答案解析」查看）")
        for i, b in enumerate(self.star_btns, 1):
            b.config(text="★" if q["stars"] >= i else "☆",
                     fg="#f5a623" if q["stars"] >= i else "#999999")

    @staticmethod
    def _set_text(widget, text):
        widget.config(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", text)
        widget.config(state="disabled")

    # ----- 操作 -----
    def move(self, delta):
        vis = self.visible()
        if vis:
            self.index = (self.index + delta) % len(vis)
            self.show_answer = False
            self.refresh()

    def set_stars(self, n):
        vis = self.visible()
        if not vis:
            return
        q = self.store.bank["questions"][vis[self.index]]
        q["stars"] = 0 if q["stars"] == n else n
        self.store.save()
        self.refresh()

    def toggle_answer(self):
        self.show_answer = not self.show_answer
        self.refresh()

    def set_filter(self, val):
        self.filter_stars = val
        self.index = 0
        self.show_answer = False
        self.refresh()

    def on_always(self):
        self.store.always_show = self.always_var.get()
        self.store.save()
        self.refresh()

    def on_bank_change(self, _event):
        self.store.current = self.bank_box.current()
        self.index = 0
        self.filter_stars = None
        self.store.save()
        self.refresh()

    def rename_bank(self):
        name = simpledialog.askstring("重命名题库", "新名称：",
                                      initialvalue=self.store.bank["name"], parent=self)
        if name and name.strip():
            self.store.bank["name"] = name.strip()
            self.store.save()
            self.refresh()

    def delete_bank(self):
        if len(self.store.banks) <= 1:
            messagebox.showinfo("提示", "至少保留一个题库。")
            return
        if messagebox.askyesno("删除题库", f"确定删除「{self.store.bank['name']}」吗？"):
            del self.store.banks[self.store.current]
            self.store.current = 0
            self.index = 0
            self.store.save()
            self.refresh()

    def import_file(self):
        path = filedialog.askopenfilename(
            title="选择题库文件",
            filetypes=[("题库文件", "*.pdf *.docx *.txt *.md"), ("所有文件", "*.*")])
        if not path:
            return
        try:
            questions = split_questions(extract_text(path))
        except Exception as e:
            messagebox.showerror("导入失败", str(e))
            return
        if not questions:
            messagebox.showerror("导入失败", "没有切出题目，请确认文件里有题号（如 1. 2. 3.）。")
            return
        default_name = os.path.splitext(os.path.basename(path))[0]
        PreviewDialog(self, default_name, questions, self._save_import)

    def _save_import(self, name, questions):
        self.store.banks.append({"name": name, "questions": questions})
        self.store.current = len(self.store.banks) - 1
        self.index = 0
        self.filter_stars = None
        self.store.save()
        self.refresh()

class PreviewDialog(tk.Toplevel):
    def __init__(self, parent, bank_name, questions, on_save):
        super().__init__(parent)
        self.title("导入预览")
        self.geometry("760x560")
        self.questions = questions
        self.on_save = on_save
        top = ttk.Frame(self, padding=10)
        top.pack(fill="x")
        ttk.Label(top, text="题库名称：").pack(side="left")
        self.name_var = tk.StringVar(value=bank_name)
        ttk.Entry(top, textvariable=self.name_var, width=40).pack(side="left", padx=4)
        self.info = ttk.Label(top, text="")
        self.info.pack(side="right")
        self.listbox = tk.Listbox(self, font=("Microsoft YaHei", 11))
        self.listbox.pack(fill="both", expand=True, padx=10)
        bottom = ttk.Frame(self, padding=10)
        bottom.pack(fill="x")
        ttk.Button(bottom, text="删除选中题", command=self.delete_selected).pack(side="left", padx=4)
        ttk.Button(bottom, text="与下一题合并", command=self.merge_next).pack(side="left", padx=4)
        ttk.Button(bottom, text="取消", command=self.destroy).pack(side="right", padx=4)
        ttk.Button(bottom, text="保存题库", command=self.save).pack(side="right", padx=4)
        self.reload()

    def reload(self):
        self.listbox.delete(0, "end")
        for i, q in enumerate(self.questions, 1):
            first = q["stem"].split("\n")[0][:60]
            self.listbox.insert("end", f"第 {i} 题：{first}")
        self.info.config(text=f"共切出 {len(self.questions)} 道题")

    def delete_selected(self):
        sel = self.listbox.curselection()
        if sel:
            del self.questions[sel[0]]
            self.reload()

    def merge_next(self):
        sel = self.listbox.curselection()
        if sel and sel[0] + 1 < len(self.questions):
            cur, nxt = self.questions[sel[0]], self.questions.pop(sel[0] + 1)
            cur["stem"] += "\n" + nxt["stem"]
            if nxt["answer"]:
                cur["answer"] = (cur["answer"] + "\n" + nxt["answer"]).strip()
            self.reload()

    def save(self):
        name = self.name_var.get().strip() or "未命名题库"
        self.on_save(name, self.questions)
        self.destroy()

if __name__ == "__main__":
    App().mainloop()
