#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""扫码了 电脑版 (Windows) — 本地刷题，不联网，数据与手机版不互通。
导入 PDF / Word(.docx) / TXT，自动按题号切题。
刷题逻辑与手机版一致：点星星标记掌握程度，点「下一题」确认；
没点星星直接下一题 = 已会。没有上一题。
"""
import json
import os
import re
import sys
import zipfile
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog

import customtkinter as ctk

APP_NAME = "扫码了"
VERSION = "1.2"

ctk.set_appearance_mode("light")
ctk.set_default_color_theme("blue")

ACCENT = "#f5a623"      # 怪兽黄
ACCENT_DARK = "#e08e00"
BG = "#f4f6fb"
CARD = "#ffffff"
ANSWER_BG = "#eef7ee"
TEXT = "#1f2430"
MUTED = "#7a8194"

def data_path():
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    folder = os.path.join(base, "Saomale")
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, "data.json")

def resource_path(name):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, name)

# ---------- 解析切题（与手机版同一套规则） ----------

def extract_text(path):
    ext = os.path.splitext(path)[1].lower()
    if ext == ".pdf":
        from pypdf import PdfReader
        reader = PdfReader(path)
        text = "\n".join((p.extract_text() or "") for p in reader.pages)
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
            stem, answer = body[:m.start()].strip(), body[m.start():].strip()
        else:
            stem, answer = body, ""
        if stem:
            questions.append({"stem": stem, "answer": answer, "stars": 0})
    return questions

# ---------- 数据 ----------

class Store:
    def __init__(self):
        self.path = data_path()
        self.banks, self.current, self.always_show = [], 0, False
        self.load()
        if not self.banks:
            self.banks = [{"name": "示例题库", "questions": [
                {"stem": "欢迎使用扫码了电脑版。\n点上方「导入题库」选择 PDF / Word / TXT 文件即可开始。",
                 "answer": "点星星标记掌握程度，再点「下一题」；没点星星直接下一题 = 已会。", "stars": 0},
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

class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title(f"{APP_NAME} 电脑版 v{VERSION}")
        self.geometry("940x680")
        self.minsize(760, 560)
        self.configure(fg_color=BG)
        try:
            self.iconbitmap(resource_path("icon.ico"))
        except Exception:
            pass
        self.store = Store()
        self.index = 0
        self.filter_stars = None
        self.show_answer = False
        self.pending_stars = None   # 本题已点选、待「下一题」确认的星级
        self._build()
        self.refresh()
        self.bind("<Right>", lambda e: self.next_question())
        self.bind("<space>", lambda e: self.next_question())
        for n in (1, 2, 3):
            self.bind(str(n), lambda e, n=n: self.pick_stars(n))

    def _btn(self, parent, text, command, primary=False, width=110):
        return ctk.CTkButton(parent, text=text, command=command, width=width, height=36,
                             corner_radius=18,
                             fg_color=ACCENT if primary else "#e8ecf5",
                             hover_color=ACCENT_DARK if primary else "#d9e0ef",
                             text_color="#ffffff" if primary else TEXT,
                             font=ctk.CTkFont(family="Microsoft YaHei", size=14,
                                              weight="bold" if primary else "normal"))

    def _build(self):
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=18, pady=(16, 6))
        ctk.CTkLabel(top, text="题库", font=ctk.CTkFont(family="Microsoft YaHei", size=14, weight="bold"),
                     text_color=TEXT).pack(side="left", padx=(0, 8))
        self.bank_box = ctk.CTkComboBox(top, width=300, height=36, corner_radius=12,
                                        font=ctk.CTkFont(family="Microsoft YaHei", size=14),
                                        command=self.on_bank_change)
        self.bank_box.pack(side="left", padx=4)
        self._btn(top, "导入题库", self.import_file, primary=True).pack(side="left", padx=4)
        self._btn(top, "重命名", self.rename_bank, width=84).pack(side="left", padx=2)
        self._btn(top, "删除题库", self.delete_bank, width=92).pack(side="left", padx=2)
        self._btn(top, "重刷", self.reset_bank, width=70).pack(side="left", padx=2)
        self.always_var = tk.BooleanVar(value=self.store.always_show)
        ctk.CTkSwitch(top, text="一直显示答案解析", variable=self.always_var,
                      command=self.on_always, progress_color=ACCENT,
                      font=ctk.CTkFont(family="Microsoft YaHei", size=13),
                      text_color=TEXT).pack(side="right")

        filt = ctk.CTkFrame(self, fg_color="transparent")
        filt.pack(fill="x", padx=18, pady=6)
        ctk.CTkLabel(filt, text="复习范围", font=ctk.CTkFont(family="Microsoft YaHei", size=14, weight="bold"),
                     text_color=TEXT).pack(side="left", padx=(0, 8))
        self.filter_btns = {}
        for label, val in [("未刷", None), ("已会", 0), ("一星", 1), ("二星", 2), ("三星", 3)]:
            b = self._btn(filt, label, lambda v=val: self.set_filter(v), width=84)
            b.pack(side="left", padx=3)
            self.filter_btns[val] = b
        self.count_label = ctk.CTkLabel(filt, text="", text_color=MUTED,
                                        font=ctk.CTkFont(family="Microsoft YaHei", size=13))
        self.count_label.pack(side="right")

        card = ctk.CTkFrame(self, fg_color=CARD, corner_radius=24)
        card.pack(fill="both", expand=True, padx=18, pady=10)
        self.pos_label = ctk.CTkLabel(card, text="", text_color=ACCENT_DARK,
                                      font=ctk.CTkFont(family="Microsoft YaHei", size=14, weight="bold"))
        self.pos_label.pack(anchor="w", padx=24, pady=(18, 4))
        self.stem = ctk.CTkTextbox(card, wrap="word", fg_color="transparent", text_color=TEXT,
                                   font=ctk.CTkFont(family="Microsoft YaHei", size=17), height=240)
        self.stem.pack(fill="both", expand=True, padx=18, pady=4)
        self.stem.configure(state="disabled")
        self.answer = ctk.CTkTextbox(card, wrap="word", fg_color=ANSWER_BG, corner_radius=16,
                                     text_color=TEXT, font=ctk.CTkFont(family="Microsoft YaHei", size=14),
                                     height=110)
        self.answer.pack(fill="x", padx=18, pady=(4, 18))
        self.answer.configure(state="disabled")

        bottom = ctk.CTkFrame(self, fg_color="transparent")
        bottom.pack(fill="x", padx=18, pady=(4, 18))
        self.star_btns = []
        for i in range(1, 4):
            b = ctk.CTkButton(bottom, text="☆", width=56, height=48, corner_radius=16,
                              fg_color="#ffffff", hover_color="#fff3d6", text_color="#c9cedb",
                              font=ctk.CTkFont(size=26), command=lambda n=i: self.pick_stars(n))
            b.pack(side="left", padx=4)
            self.star_btns.append(b)
        ctk.CTkLabel(bottom, text="点星星标记，不点 = 已会", text_color=MUTED,
                     font=ctk.CTkFont(family="Microsoft YaHei", size=12)).pack(side="left", padx=8)
        self._btn(bottom, "显示答案解析", self.toggle_answer, width=130).pack(side="left", padx=6)
        self._btn(bottom, "下一题 →", self.next_question, primary=True, width=150).pack(side="right", padx=4)

    # ----- 数据视图 -----
    def visible(self):
        qs = self.store.bank["questions"]
        if self.filter_stars is None:   # 「全部」= 还没刷过的题
            return [i for i, q in enumerate(qs) if not q.get("done")]
        return [i for i, q in enumerate(qs)
                if q.get("done") and q["stars"] == self.filter_stars]

    def refresh(self):
        names = [b["name"] for b in self.store.banks]
        self.bank_box.configure(values=names)
        self.bank_box.set(names[self.store.current])
        qs = self.store.bank["questions"]
        counts = [sum(1 for q in qs if q.get("done") and q["stars"] == s) for s in range(4)]
        self.count_label.configure(
            text=f"共 {len(qs)} 题 · 已会 {counts[0]} · 一星 {counts[1]} · 二星 {counts[2]} · 三星 {counts[3]}")
        for val, b in self.filter_btns.items():
            active = val == self.filter_stars
            b.configure(fg_color=ACCENT if active else "#e8ecf5",
                        text_color="#ffffff" if active else TEXT)
        vis = self.visible()
        if not vis:
            self.pos_label.configure(text="未刷的题刷完了 🎉" if self.filter_stars is None else "这个范围里还没有题")
            self._set_text(self.stem, "全部题目都已归档，去「已会 / 一星 / 二星 / 三星」里复习，或点「重刷」从头来。" if self.filter_stars is None else "给题目点星星后，就能在这里按星级集中复习。")
            self._set_text(self.answer, "")
            self._paint_stars(0)
            return
        self.index = max(0, min(self.index, len(vis) - 1))
        q = qs[vis[self.index]]
        self.pos_label.configure(text=f"第 {self.index + 1} / {len(vis)} 题")
        self._set_text(self.stem, q["stem"])
        show = self.show_answer or self.store.always_show
        self._set_text(self.answer, q["answer"] if show else "（答案已隐藏，点「显示答案解析」查看）")
        self._paint_stars(self.pending_stars if self.pending_stars is not None else q["stars"])

    def _paint_stars(self, stars):
        for i, b in enumerate(self.star_btns, 1):
            on = stars >= i
            b.configure(text="★" if on else "☆",
                        text_color=ACCENT if on else "#c9cedb",
                        fg_color="#fff3d6" if on else "#ffffff")

    @staticmethod
    def _set_text(widget, text):
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", text)
        widget.configure(state="disabled")

    # ----- 操作：点星星 -> 下一题确认；不点星星 -> 已会 -----
    def pick_stars(self, n):
        if not self.visible():
            return
        self.pending_stars = 0 if self.pending_stars == n else n
        self._paint_stars(self.pending_stars)

    def next_question(self):
        vis = self.visible()
        if not vis:
            return
        q = self.store.bank["questions"][vis[self.index]]
        q["stars"] = self.pending_stars if self.pending_stars is not None else 0
        q["done"] = True   # 刷过就离开「全部」，进对应档位
        self.pending_stars = None
        self.store.save()
        self.show_answer = False
        # 星级变化可能让本题离开当前筛选范围，索引不前进即可落到下一题
        new_vis = self.visible()
        if new_vis:
            # 还留在当前范围（档位没变）就前进一题；离开了则原地落到下一题
            if vis[self.index] in new_vis:
                self.index = (new_vis.index(vis[self.index]) + 1) % len(new_vis)
            else:
                self.index = min(self.index, len(new_vis) - 1)
        self.refresh()

    def toggle_answer(self):
        self.show_answer = not self.show_answer
        self.refresh()

    def set_filter(self, val):
        self.filter_stars = val
        self.index = 0
        self.pending_stars = None
        self.show_answer = False
        self.refresh()

    def on_always(self):
        self.store.always_show = self.always_var.get()
        self.store.save()
        self.refresh()

    def on_bank_change(self, name):
        names = [b["name"] for b in self.store.banks]
        if name in names:
            self.store.current = names.index(name)
            self.index = 0
            self.filter_stars = None
            self.pending_stars = None
            self.store.save()
            self.refresh()

    def reset_bank(self):
        if messagebox.askyesno("重刷", "把当前题库全部题目恢复为未刷？星级记录会清空。"):
            for q in self.store.bank["questions"]:
                q["done"] = False
                q["stars"] = 0
            self.index, self.filter_stars, self.pending_stars = 0, None, None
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
        PreviewDialog(self, os.path.splitext(os.path.basename(path))[0],
                      questions, self._save_import)

    def _save_import(self, name, questions):
        self.store.banks.append({"name": name, "questions": questions})
        self.store.current = len(self.store.banks) - 1
        self.index = 0
        self.filter_stars = None
        self.store.save()
        self.refresh()

class PreviewDialog(ctk.CTkToplevel):
    def __init__(self, parent, bank_name, questions, on_save):
        super().__init__(parent)
        self.title("导入预览")
        self.geometry("780x580")
        self.configure(fg_color=BG)
        self.questions, self.on_save = questions, on_save
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=16, pady=12)
        ctk.CTkLabel(top, text="题库名称", font=ctk.CTkFont(family="Microsoft YaHei", size=14, weight="bold"),
                     text_color=TEXT).pack(side="left", padx=(0, 8))
        self.name_var = tk.StringVar(value=bank_name)
        ctk.CTkEntry(top, textvariable=self.name_var, width=340, height=36, corner_radius=12,
                     font=ctk.CTkFont(family="Microsoft YaHei", size=14)).pack(side="left", padx=4)
        self.info = ctk.CTkLabel(top, text="", text_color=MUTED,
                                 font=ctk.CTkFont(family="Microsoft YaHei", size=13))
        self.info.pack(side="right")
        self.listbox = tk.Listbox(self, font=("Microsoft YaHei", 11), relief="flat",
                                  bg="#ffffff", highlightthickness=0)
        self.listbox.pack(fill="both", expand=True, padx=16)
        bottom = ctk.CTkFrame(self, fg_color="transparent")
        bottom.pack(fill="x", padx=16, pady=12)
        parent._btn(bottom, "删除选中题", self.delete_selected).pack(side="left", padx=4)
        parent._btn(bottom, "与下一题合并", self.merge_next, width=130).pack(side="left", padx=4)
        parent._btn(bottom, "取消", self.destroy, width=84).pack(side="right", padx=4)
        parent._btn(bottom, "保存题库", self.save, primary=True).pack(side="right", padx=4)
        self.reload()
        self.grab_set()

    def reload(self):
        self.listbox.delete(0, "end")
        for i, q in enumerate(self.questions, 1):
            self.listbox.insert("end", f"第 {i} 题：{q['stem'].splitlines()[0][:60]}")
        self.info.configure(text=f"共切出 {len(self.questions)} 道题")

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
        self.on_save(self.name_var.get().strip() or "未命名题库", self.questions)
        self.destroy()

if __name__ == "__main__":
    App().mainloop()
