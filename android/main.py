#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""扫码了 安卓版 — 本地刷题，不联网，数据与手机/电脑版不互通。
导入 PDF / Word(.docx) / TXT 自动切题；点星星标记，没点直接下一题 = 已会。
"""
import json
import os
import re
import zipfile

from kivy.app import App
from kivy.core.text import LabelBase
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.filechooser import FileChooserListView
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner
from kivy.uix.textinput import TextInput
from kivy.uix.togglebutton import ToggleButton
from kivy.utils import get_color_from_hex

# 中文字体：打包时把 NotoSansSC 放同目录；没有则用系统默认
for _f in ("NotoSansSC-Regular.otf", "font.ttf"):
    if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), _f)):
        LabelBase.register(name="CN", fn_regular=os.path.join(
            os.path.dirname(os.path.abspath(__file__)), _f))
        FONT = "CN"
        break
else:
    FONT = "Roboto"

ACCENT = get_color_from_hex("#f5a623")
BG = get_color_from_hex("#f4f6fb")
CARD = get_color_from_hex("#ffffff")
ANSWER_BG = get_color_from_hex("#eef7ee")
TEXT = get_color_from_hex("#1f2430")
MUTED = get_color_from_hex("#7a8194")
CHIP = get_color_from_hex("#e8ecf5")

# ---------- 解析切题（与其它版本同一套规则） ----------

def extract_text(path):
    ext = os.path.splitext(path)[1].lower()
    if ext == ".pdf":
        from pypdf import PdfReader
        text = "\n".join((p.extract_text() or "") for p in PdfReader(path).pages)
        if not text.strip():
            raise ValueError("没有从 PDF 里提取到文字，扫描版请换文字版。")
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
        raise ValueError("文本编码无法识别。")
    raise ValueError(f"不支持 {ext} 文件，请选择 PDF、Word(.docx) 或 TXT。")

QUESTION_START = re.compile(
    r"^\s*(?:第\s*\d+\s*题\s*[:：.、)]?|[(（]\s*\d+\s*[)）]|\d+\s*[.、)）:：]|[一二三四五六七八九十]+\s*[、.])\s*")
ANSWER_MARK = re.compile(r"(?:【\s*(?:答案|解析)\s*】|(?:答案|解析|参考答案)\s*[:：])")

def split_questions(text):
    chunks, current = [], None
    for ln in text.replace("\r\n", "\n").split("\n"):
        ln = ln.rstrip()
        if QUESTION_START.match(ln) and ln.strip():
            if current:
                chunks.append(current)
            current = [QUESTION_START.sub("", ln, count=1)]
        elif current is not None:
            current.append(ln)
    if current:
        chunks.append(current)
    out = []
    for chunk in chunks:
        body = "\n".join(chunk).strip()
        if not body:
            continue
        m = ANSWER_MARK.search(body)
        stem, answer = (body[:m.start()].strip(), body[m.start():].strip()) if m else (body, "")
        if stem:
            out.append({"stem": stem, "answer": answer, "stars": 0})
    return out

# ---------- 数据 ----------

class Store:
    def __init__(self, folder):
        self.path = os.path.join(folder, "data.json")
        self.banks, self.current, self.always_show = [], 0, False
        try:
            d = json.load(open(self.path, encoding="utf-8"))
            self.banks, self.current = d.get("banks", []), d.get("current", 0)
            self.always_show = d.get("always_show", False)
        except Exception:
            pass
        if not self.banks:
            self.banks = [{"name": "示例题库", "questions": [
                {"stem": "欢迎使用扫码了安卓版。\n点「导入」选择 PDF / Word / TXT 文件即可开始。",
                 "answer": "点星星标记，再点「下一题」；没点星星直接下一题 = 已会。", "stars": 0},
                {"stem": "示例题：1 + 1 = ?\nA. 1   B. 2   C. 3",
                 "answer": "答案：B\n解析：基础加法。", "stars": 0}]}]
            self.save()

    def save(self):
        json.dump({"banks": self.banks, "current": self.current,
                   "always_show": self.always_show},
                  open(self.path, "w", encoding="utf-8"), ensure_ascii=False)

    @property
    def bank(self):
        return self.banks[min(self.current, len(self.banks) - 1)]

# ---------- 界面 ----------

def btn(text, primary=False, **kw):
    return Button(text=text, font_name=FONT, background_normal="",
                  background_color=ACCENT if primary else CHIP,
                  color=(1, 1, 1, 1) if primary else TEXT, **kw)

def label(text, size=15, color=TEXT, bold=False, **kw):
    return Label(text=text, font_name=FONT, font_size=dp(size), color=color,
                 bold=bold, halign="left", valign="top", **kw)

class SaomaleApp(App):
    title = "扫码了"

    def build(self):
        self.store = Store(self.user_data_dir)
        self.index, self.filter_stars = 0, None
        self.show_answer, self.pending_stars = False, None

        root = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(8))
        with root.canvas.before:
            from kivy.graphics import Color, Rectangle
            Color(*BG)
            self._bg = Rectangle(pos=root.pos, size=root.size)
        root.bind(pos=lambda w, v: setattr(self._bg, "pos", v),
                  size=lambda w, v: setattr(self._bg, "size", v))

        top = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(6))
        self.bank_spinner = Spinner(text="", values=[], font_name=FONT,
                                    background_normal="", background_color=CARD, color=TEXT)
        self.bank_spinner.bind(text=self.on_bank_change)
        top.add_widget(self.bank_spinner)
        top.add_widget(btn("导入", primary=True, size_hint_x=None, width=dp(76),
                           on_release=lambda *_: self.open_file_chooser()))
        top.add_widget(btn("重命名", size_hint_x=None, width=dp(76),
                           on_release=lambda *_: self.rename_bank()))
        top.add_widget(btn("删除", size_hint_x=None, width=dp(64),
                           on_release=lambda *_: self.delete_bank()))
        top.add_widget(btn("重刷", size_hint_x=None, width=dp(64),
                           on_release=lambda *_: self.reset_bank()))
        root.add_widget(top)

        filt = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(6))
        self.filter_btns = {}
        for text, val in [("未刷", None), ("已会", 0), ("一星", 1), ("二星", 2), ("三星", 3)]:
            b = ToggleButton(text=text, font_name=FONT, group="filter",
                             background_normal="", background_color=CHIP, color=TEXT)
            b.bind(on_release=lambda w, v=val: self.set_filter(v))
            filt.add_widget(b)
            self.filter_btns[val] = b
        self.always_btn = ToggleButton(text="一直显示答案", font_name=FONT,
                                       background_normal="", background_color=CHIP, color=TEXT)
        self.always_btn.bind(on_release=self.on_always)
        filt.add_widget(self.always_btn)
        root.add_widget(filt)

        self.count_label = label("", size=13, color=MUTED, size_hint_y=None, height=dp(22))
        root.add_widget(self.count_label)
        self.pos_label = label("", size=15, color=get_color_from_hex("#e08e00"),
                               bold=True, size_hint_y=None, height=dp(26))
        root.add_widget(self.pos_label)

        scroll = ScrollView()
        card = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(10),
                         padding=dp(14))
        card.bind(minimum_height=card.setter("height"))
        self.stem = label("", size=18)
        self.stem.bind(width=lambda w, v: setattr(w, "text_size", (v, None)),
                       texture_size=lambda w, v: setattr(w, "height", v[1]))
        self.stem.size_hint_y = None
        card.add_widget(self.stem)
        self.answer = label("", size=15)
        self.answer.bind(width=lambda w, v: setattr(w, "text_size", (v, None)),
                         texture_size=lambda w, v: setattr(w, "height", v[1]))
        self.answer.size_hint_y = None
        card.add_widget(self.answer)
        scroll.add_widget(card)
        root.add_widget(scroll)

        bottom = BoxLayout(size_hint_y=None, height=dp(56), spacing=dp(6))
        self.star_btns = []
        for i in range(1, 4):
            b = Button(text="☆", font_name=FONT, font_size=dp(28), background_normal="",
                       background_color=CARD, color=get_color_from_hex("#c9cedb"),
                       size_hint_x=None, width=dp(58))
            b.bind(on_release=lambda w, n=i: self.pick_stars(n))
            bottom.add_widget(b)
            self.star_btns.append(b)
        bottom.add_widget(btn("显示答案", on_release=lambda *_: self.toggle_answer()))
        bottom.add_widget(btn("下一题 →", primary=True,
                              on_release=lambda *_: self.next_question()))
        root.add_widget(bottom)
        hint = label("点星星标记，不点直接下一题 = 已会", size=12, color=MUTED,
                     size_hint_y=None, height=dp(20))
        root.add_widget(hint)

        if self.store.always_show:
            self.always_btn.state = "down"
        self.refresh()
        return root

    # ----- 逻辑 -----
    def visible(self):
        qs = self.store.bank["questions"]
        if self.filter_stars is None:   # 「全部」= 还没刷过的题
            return [i for i, q in enumerate(qs) if not q.get("done")]
        return [i for i, q in enumerate(qs)
                if q.get("done") and q["stars"] == self.filter_stars]

    def refresh(self):
        names = [b["name"] for b in self.store.banks]
        self.bank_spinner.values = names
        self.bank_spinner.text = names[self.store.current]
        qs = self.store.bank["questions"]
        counts = [sum(1 for q in qs if q.get("done") and q["stars"] == s) for s in range(4)]
        self.count_label.text = (f"共 {len(qs)} 题 · 已会 {counts[0]} · "
                                 f"一星 {counts[1]} · 二星 {counts[2]} · 三星 {counts[3]}")
        for val, b in self.filter_btns.items():
            active = val == self.filter_stars
            b.state = "down" if active else "normal"
            b.background_color = ACCENT if active else CHIP
            b.color = (1, 1, 1, 1) if active else TEXT
        vis = self.visible()
        if not vis:
            self.pos_label.text = "未刷的题刷完了" if self.filter_stars is None else "这个范围里还没有题"
            self.stem.text = "全部题目都已归档，去各星级里复习，或点「重刷」从头来。" if self.filter_stars is None else "给题目点星星后，就能在这里按星级集中复习。"
            self.answer.text = ""
            self.paint_stars(0)
            return
        self.index = max(0, min(self.index, len(vis) - 1))
        q = qs[vis[self.index]]
        self.pos_label.text = f"第 {self.index + 1} / {len(vis)} 题"
        self.stem.text = q["stem"]
        show = self.show_answer or self.store.always_show
        self.answer.text = q["answer"] if show else "（答案已隐藏，点「显示答案」查看）"
        self.paint_stars(self.pending_stars if self.pending_stars is not None else q["stars"])

    def paint_stars(self, stars):
        for i, b in enumerate(self.star_btns, 1):
            on = stars >= i
            b.text = "★" if on else "☆"
            b.color = ACCENT if on else get_color_from_hex("#c9cedb")

    def pick_stars(self, n):
        if self.visible():
            self.pending_stars = 0 if self.pending_stars == n else n
            self.paint_stars(self.pending_stars)

    def next_question(self):
        vis = self.visible()
        if not vis:
            return
        q = self.store.bank["questions"][vis[self.index]]
        q["stars"] = self.pending_stars if self.pending_stars is not None else 0
        q["done"] = True   # 刷过就离开「全部」，进对应档位
        self.pending_stars, self.show_answer = None, False
        self.store.save()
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
        self.filter_stars, self.index = val, 0
        self.pending_stars, self.show_answer = None, False
        self.refresh()

    def on_always(self, widget):
        self.store.always_show = widget.state == "down"
        self.store.save()
        self.refresh()

    def on_bank_change(self, _spinner, name):
        names = [b["name"] for b in self.store.banks]
        if name in names and names.index(name) != self.store.current:
            self.store.current = names.index(name)
            self.index, self.filter_stars, self.pending_stars = 0, None, None
            self.store.save()
            self.refresh()

    def popup_text(self, title, initial, on_ok):
        box = BoxLayout(orientation="vertical", spacing=dp(10), padding=dp(12))
        entry = TextInput(text=initial, font_name=FONT, multiline=False,
                          size_hint_y=None, height=dp(48))
        box.add_widget(entry)
        row = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
        popup = Popup(title=title, title_font=FONT, content=box,
                      size_hint=(0.88, None), height=dp(190))
        row.add_widget(btn("取消", on_release=lambda *_: popup.dismiss()))
        row.add_widget(btn("确定", primary=True,
                           on_release=lambda *_: (popup.dismiss(), on_ok(entry.text))))
        box.add_widget(row)
        popup.open()

    def reset_bank(self):
        for q in self.store.bank["questions"]:
            q["done"] = False
            q["stars"] = 0
        self.index, self.filter_stars, self.pending_stars = 0, None, None
        self.store.save()
        self.refresh()
        self.show_msg("已恢复为未刷，从头开始。")

    def rename_bank(self):
        def ok(name):
            if name.strip():
                self.store.bank["name"] = name.strip()
                self.store.save()
                self.refresh()
        self.popup_text("重命名题库", self.store.bank["name"], ok)

    def delete_bank(self):
        if len(self.store.banks) <= 1:
            self.show_msg("至少保留一个题库。")
            return
        box = BoxLayout(orientation="vertical", spacing=dp(10), padding=dp(12))
        box.add_widget(label(f"确定删除「{self.store.bank['name']}」吗？"))
        row = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
        popup = Popup(title="删除题库", title_font=FONT, content=box,
                      size_hint=(0.88, None), height=dp(190))
        row.add_widget(btn("取消", on_release=lambda *_: popup.dismiss()))
        def do_delete(*_):
            popup.dismiss()
            del self.store.banks[self.store.current]
            self.store.current, self.index = 0, 0
            self.store.save()
            self.refresh()
        row.add_widget(btn("删除", primary=True, on_release=do_delete))
        box.add_widget(row)
        popup.open()

    def show_msg(self, text):
        box = BoxLayout(orientation="vertical", spacing=dp(10), padding=dp(12))
        box.add_widget(label(text))
        popup = Popup(title="提示", title_font=FONT, content=box,
                      size_hint=(0.88, None), height=dp(200))
        box.add_widget(btn("知道了", primary=True, size_hint_y=None, height=dp(48),
                           on_release=lambda *_: popup.dismiss()))
        popup.open()

    def open_file_chooser(self):
        chooser = FileChooserListView(
            filters=["*.pdf", "*.docx", "*.txt", "*.md"],
            path="/storage/emulated/0" if os.path.exists("/storage/emulated/0")
            else os.path.expanduser("~"))
        box = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(8))
        box.add_widget(chooser)
        row = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
        popup = Popup(title="选择题库文件", title_font=FONT, content=box,
                      size_hint=(0.95, 0.9))
        row.add_widget(btn("取消", on_release=lambda *_: popup.dismiss()))
        def choose(*_):
            if chooser.selection:
                popup.dismiss()
                self.import_path(chooser.selection[0])
        row.add_widget(btn("导入这个文件", primary=True, on_release=choose))
        box.add_widget(row)
        popup.open()

    def import_path(self, path):
        try:
            questions = split_questions(extract_text(path))
        except Exception as e:
            self.show_msg(f"导入失败：{e}")
            return
        if not questions:
            self.show_msg("没有切出题目，请确认文件里有题号（如 1. 2. 3.）。")
            return
        self.preview(os.path.splitext(os.path.basename(path))[0], questions)

    def preview(self, bank_name, questions):
        box = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
        name_entry = TextInput(text=bank_name, font_name=FONT, multiline=False,
                               size_hint_y=None, height=dp(46))
        box.add_widget(name_entry)
        info = label(f"共切出 {len(questions)} 道题，点题目可删除误切的", size=13, color=MUTED,
                     size_hint_y=None, height=dp(24))
        box.add_widget(info)
        scroll = ScrollView()
        lst = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(4))
        lst.bind(minimum_height=lst.setter("height"))
        scroll.add_widget(lst)
        box.add_widget(scroll)
        popup = Popup(title="导入预览", title_font=FONT, content=box,
                      size_hint=(0.95, 0.92))

        def reload_list():
            lst.clear_widgets()
            info.text = f"共切出 {len(questions)} 道题，点题目可删除误切的"
            for i, q in enumerate(questions):
                b = btn(f"第 {i + 1} 题：{q['stem'].splitlines()[0][:40]}",
                        size_hint_y=None, height=dp(44))
                b.halign = "left"
                b.bind(on_release=lambda w, idx=i: (questions.pop(idx), reload_list()))
                lst.add_widget(b)
        reload_list()

        row = BoxLayout(size_hint_y=None, height=dp(50), spacing=dp(8))
        row.add_widget(btn("取消", on_release=lambda *_: popup.dismiss()))
        def save(*_):
            popup.dismiss()
            self.store.banks.append(
                {"name": name_entry.text.strip() or "未命名题库", "questions": questions})
            self.store.current = len(self.store.banks) - 1
            self.index, self.filter_stars = 0, None
            self.store.save()
            self.refresh()
        row.add_widget(btn("保存题库", primary=True, on_release=save))
        box.add_widget(row)
        popup.open()

if __name__ == "__main__":
    SaomaleApp().run()
