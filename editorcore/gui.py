"""tkinter GUI：文件树 | 多标签编辑（行号+高亮）| 状态栏。分组工具栏，深浅一致。"""
import tkinter as tk
from pathlib import Path
from tkinter import ttk, messagebox, filedialog, simpledialog
from .core import (VERSION, Document, open_file, save_file, list_tree, collect_files,
                   tokenize, find_all, replace_all, search_in_folder, fuzzy_filter,
                   search_commands, RecentFiles, default_config_path, clamp_font_size,
                   bracket_pairs, extract_symbols, replace_in_folder, duplicate_lines, delete_lines,
                   move_lines, toggle_comment, join_lines, sort_lines, dedupe_lines,
                   tidy_text, Bookmarks, save_session, load_session,
                   word_at, select_next_occurrence,
                   fold_ranges, fold_key, prune_folded, toggle_fold, fold_current,
                   unfold_current, fold_all, unfold_all, fold_to_level,
                   fold_regions_only, unfold_regions_only, reveal_line, sticky_bar_items,
                   THEMES, LargeFileError, BinaryFileError, OverwriteRefused)


class Tab:
    def __init__(self, frame, doc, text, gutter, sticky_bar=None, editor_row=None):
        self.frame, self.doc, self.text, self.gutter = frame, doc, text, gutter
        self.sticky_bar, self.editor_row = sticky_bar, editor_row
        self.sticky_labels = []      # 粘性栏每层一个可点击 Label
        self._sticky_sig = None      # 条目签名缓存，未变不重建防闪烁
        self.bookmarks = Bookmarks()
        self.folded = set()          # {(start,end)} 视图状态，不进文件内容
        self._ranges_text = None     # fold_ranges 缓存（按文本内容失效）
        self._ranges = []


def run_gui(initial_path=None, smoke=False):
    root = tk.Tk()
    root.title(f"小狗编辑器 v{VERSION}")
    root.geometry("1180x720")
    # 粘性滚动开关默认开（学 VS Code editor.stickyScroll.enabled），会话 settings 持久化
    _saved = load_session(default_config_path().parent / "session.json")["settings"]
    state = {"folder": None, "theme": "dark", "font": 12, "tabs": [],
             "sticky": bool(_saved.get("sticky_scroll", True))}
    recent = RecentFiles.load(default_config_path())
    status = tk.StringVar(value="就绪")
    themed = []  # (widget, role) role: text|list|tree

    # ---------- 布局：工具栏(分组) / 主区(树+标签) / 状态栏 ----------
    bar = ttk.Frame(root); bar.pack(fill="x", padx=6, pady=4)

    def group(title):
        f = ttk.LabelFrame(bar, text=title); f.pack(side="left", padx=4, pady=2, fill="y"); return f

    g_file, g_edit, g_view, g_line = group("文件"), group("编辑/查找"), group("视图"), group("行操作")
    g_fold = group("折叠")
    body = ttk.PanedWindow(root, orient="horizontal"); body.pack(fill="both", expand=True, padx=6)
    left = ttk.Frame(body); right = ttk.Frame(body)
    body.add(left, weight=1); body.add(right, weight=4)
    ttk.Label(left, text="文件树（点击打开）").pack(anchor="w")
    tree = ttk.Treeview(left, show="tree", selectmode="browse")
    tree.pack(fill="both", expand=True)
    notebook = ttk.Notebook(right); notebook.pack(fill="both", expand=True)
    ttk.Label(root, textvariable=status, relief="sunken", anchor="w").pack(fill="x", side="bottom")

    def theme():
        return THEMES[state["theme"]]

    def font():
        return ("Consolas", state["font"]) if False else ("TkFixedFont", state["font"])

    # ---------- 标签页 ----------
    def current():
        if not state["tabs"]:
            return None
        idx = notebook.index(notebook.select()) if notebook.select() else 0
        return state["tabs"][idx] if 0 <= idx < len(state["tabs"]) else None

    def refresh_title(tab):
        notebook.tab(tab.frame, text=tab.doc.title)

    def update_status(tab=None):
        tab = tab or current()
        if not tab:
            status.set("就绪 · UTF-8"); return
        idx = tab.text.index("insert")
        line, col = idx.split(".")
        status.set(f"{tab.doc.path or '未命名'} · 行 {line}, 列 {int(col) + 1} · "
                   f"{tab.doc.encoding} · {tab.doc.language} · 字号 {state['font']} · "
                   f"折叠 {len(tab.folded)} 区 · "
                   f"{'未保存' if tab.doc.dirty else '已保存'}{' · 只读' if tab.doc.readonly else ''}")
        refresh_sticky(tab)

    # ---------- 粘性滚动顶栏（学 VS Code Sticky Scroll，只学思路自写） ----------
    # 口径：编辑器上方每层作用域一行、外层在前、最多 5 层保留最内层；
    # 顶层/无作用域或开关关闭时整栏隐藏、不占高度。点击某层跳回其起始行。
    def refresh_sticky(tab):
        if tab is None or tab.sticky_bar is None:
            return
        line = int(tab.text.index("insert").split(".")[0])
        items = sticky_bar_items(tab.text.get("1.0", "end-1c"), line,
                                 tab.doc.language, enabled=state["sticky"])
        sig = (state["sticky"], state["theme"], state["font"],
               tuple((i["line"], i["label"]) for i in items))
        if sig == tab._sticky_sig:
            return
        tab._sticky_sig = sig
        for w in tab.sticky_labels:
            w.destroy()
        tab.sticky_labels = []
        if not items:
            tab.sticky_bar.pack_forget()
            return
        t = theme()
        for i in items:
            lbl = tk.Label(tab.sticky_bar, text="  " * i["depth"] + i["label"],
                           anchor="w", cursor="hand2", bg=t["gutter_bg"], fg=t["fg"],
                           font=(font()[0], max(8, state["font"] - 1)), padx=6, pady=1)
            lbl.pack(fill="x")
            lbl.bind("<Button-1>", lambda _e, tab=tab, ln=i["line"]: jump_to_scope(tab, ln))
            tab.sticky_labels.append(lbl)
        tab.sticky_bar.configure(bg=t["gutter_bg"])
        if not tab.sticky_bar.winfo_ismapped():
            tab.sticky_bar.pack(fill="x", before=tab.editor_row)

    def jump_to_scope(tab, line):
        reveal(tab, line)  # 起始行被折叠遮住时先自动展开
        tab.text.mark_set("insert", f"{line}.0")
        tab.text.see("insert"); tab.text.focus_set()
        update_status(tab)
        status.set(f"已跳回作用域起始行 {line}（粘性滚动）")

    def toggle_sticky():
        state["sticky"] = not state["sticky"]
        for tab in state["tabs"]:
            tab._sticky_sig = None; refresh_sticky(tab)
        persist_session()  # 开关状态存会话 settings，下次启动恢复
        status.set(f"粘性滚动已{'开启' if state['sticky'] else '关闭（顶栏隐藏）'}")

    def apply_highlight(tab):
        t = theme()
        for kind in ("keyword", "string", "comment", "number", "heading", "key", "link"):
            tab.text.tag_remove(kind, "1.0", "end")
            tab.text.tag_configure(kind, foreground=t[kind])
        text = tab.text.get("1.0", "end-1c")
        for tok in tokenize(text, tab.doc.language):
            tab.text.tag_add(tok.kind, f"1.0+{tok.start}c", f"1.0+{tok.end}c")
        for i in range(4):  # 彩虹括号（按嵌套深度循环 4 色，深浅主题一致）
            tab.text.tag_remove(f"bracket{i}", "1.0", "end")
            tab.text.tag_configure(f"bracket{i}", foreground=t[f"bracket{i}"])
        for pos, _ch, depth, _match in bracket_pairs(text, tab.doc.language):
            tab.text.tag_add(f"bracket{depth % 4}", f"1.0+{pos}c", f"1.0+{pos + 1}c")

    # ---------- 代码折叠渲染（tkinter elide tag，学 VS Code gutter 折叠） ----------
    def tab_ranges(tab):
        text = tab.text.get("1.0", "end-1c")
        if tab._ranges_text != text:
            tab._ranges_text, tab._ranges = text, fold_ranges(text)
        return tab._ranges

    def apply_folds(tab):
        """按 tab.folded 用 elide tag 隐藏折叠区后续行（首行保留+下划线标记）。
        只改视图 tag，不改文本，保存内容与折叠前逐字一致。"""
        ranges = tab_ranges(tab)
        tab.folded = prune_folded(ranges, tab.folded)
        tab.text.tag_configure("folded", elide=True)
        tab.text.tag_configure("fold_head", underline=True)
        tab.text.tag_remove("folded", "1.0", "end")
        tab.text.tag_remove("fold_head", "1.0", "end")
        for r in ranges:
            if fold_key(r) in tab.folded:
                tab.text.tag_add("folded", f"{r['start']}.end", f"{r['end']}.end")
                tab.text.tag_add("fold_head", f"{r['start']}.0", f"{r['start']}.end")
        sync_gutter(tab)

    def reveal(tab, line):
        """跳转到被折叠隐藏的行前自动展开遮住它的折叠区。"""
        new, revealed = reveal_line(tab_ranges(tab), tab.folded, line)
        if revealed:
            tab.folded = new; apply_folds(tab)
        return revealed

    def sync_gutter(tab):
        lines = int(tab.text.index("end-1c").split(".")[0])
        starts = {r["start"]: fold_key(r) in tab.folded for r in tab_ranges(tab)}
        def label(i):
            marker = "▸" if starts.get(i) else ("▾" if i in starts else " ")
            return ("●" if i in tab.bookmarks.lines else " ") + marker + str(i)
        tab.gutter.configure(state="normal")
        tab.gutter.delete("1.0", "end")
        tab.gutter.insert("1.0", "\n".join(label(i) for i in range(1, lines + 1)))
        tab.gutter.tag_configure("folded", elide=True)
        for r in tab_ranges(tab):  # 行号栏同步隐藏，与正文对齐
            if fold_key(r) in tab.folded:
                tab.gutter.tag_add("folded", f"{r['start']}.end", f"{r['end']}.end")
        tab.gutter.configure(state="disabled")
        tab.gutter.yview_moveto(tab.text.yview()[0])

    def style_tab(tab):
        t = theme()
        for w, bg, fg in ((tab.text, t["bg"], t["fg"]), (tab.gutter, t["gutter_bg"], t["gutter_fg"])):
            w.configure(bg=bg, fg=fg, font=font(), insertbackground=t["fg"],
                        selectbackground=t["select"])
        apply_highlight(tab); sync_gutter(tab)
        tab._sticky_sig = None; refresh_sticky(tab)  # 主题/字号变化时粘性栏同步

    def add_tab(doc):
        for tab in state["tabs"]:  # 已打开则切换
            if doc.path and tab.doc.path == doc.path:
                notebook.select(tab.frame); return tab
        frame = ttk.Frame(notebook)
        sticky_bar = tk.Frame(frame)  # 粘性作用域栏（无作用域时隐藏不占高，见 refresh_sticky）
        editor_row = ttk.Frame(frame)
        editor_row.pack(fill="both", expand=True)
        gutter = tk.Text(editor_row, width=7, padx=4, takefocus=0, state="disabled", wrap="none")
        gutter.pack(side="left", fill="y")
        yscroll = ttk.Scrollbar(editor_row, orient="vertical")
        text = tk.Text(editor_row, wrap="none", undo=True,
                       state="disabled" if doc.readonly else "normal")
        yscroll.configure(command=lambda *a: (text.yview(*a), gutter.yview(*a)))
        yscroll.pack(side="right", fill="y")
        text.pack(side="left", fill="both", expand=True)
        if doc.readonly:
            text.configure(state="normal")
        text.insert("1.0", doc.text)
        if doc.readonly:
            text.configure(state="disabled")
        text.edit_modified(False)
        tab = Tab(frame, doc, text, gutter, sticky_bar, editor_row)
        # 滚动时也刷新粘性栏（条目签名未变时 refresh_sticky 直接返回，不闪烁）
        text.configure(yscrollcommand=lambda *a: (yscroll.set(*a),
                       text.after_idle(lambda: refresh_sticky(tab))))
        state["tabs"].append(tab)
        notebook.add(frame, text=doc.title)
        notebook.select(frame)

        def on_modified(_e=None, tab=tab):
            if tab.text.edit_modified():
                if not tab.doc.readonly:
                    tab.doc.text = tab.text.get("1.0", "end-1c")
                    tab.doc.dirty = True
                # 编辑后按新内容重算折叠区，失效折叠自动清除（apply_folds 内 prune）
                refresh_title(tab); apply_folds(tab); update_status(tab)
                tab.text.after(300, lambda: apply_highlight(tab))
                tab.text.edit_modified(False)
        text.bind("<<Modified>>", on_modified)

        def on_gutter_click(event, tab=tab):
            # 行号栏 ▸/▾ 点击折叠/展开该行折叠区，Shift+Click 递归（学 VS Code）
            line = int(tab.gutter.index(f"@{event.x},{event.y}").split(".")[0])
            if any(r["start"] == line for r in tab_ranges(tab)):
                tab.folded, target = toggle_fold(tab_ranges(tab), tab.folded, line,
                                                  recursive=bool(event.state & 0x1))
                apply_folds(tab); update_status(tab)
                status.set(f"第{line}行折叠区已{'折叠 ▸' if fold_key(target) in tab.folded else '展开 ▾'}"
                           f"（共折叠 {len(tab.folded)} 区）")
            return "break"
        gutter.bind("<Button-1>", on_gutter_click)
        text.bind("<KeyRelease>", lambda e, tab=tab: update_status(tab))
        text.bind("<ButtonRelease-1>", lambda e, tab=tab: update_status(tab))
        text.bind("<MouseWheel>", lambda e, tab=tab: tab.gutter.yview_moveto(tab.text.yview()[0]))
        style_tab(tab); update_status(tab)
        return tab

    def open_path(path):
        try:
            doc = open_file(path)
        except LargeFileError as e:
            ans = messagebox.askyesnocancel(
                "大文件保护", f"文件 {e.size // 1024} KB 超过 2 MB。\n是=只读打开，否=拒绝，取消=放弃")
            if ans is not True:
                status.set("已拒绝打开大文件"); return None
            doc = open_file(path, readonly_large=True)
        except BinaryFileError as e:
            messagebox.showwarning("无法打开", str(e)); return None
        except OSError as e:
            messagebox.showerror("打开失败", str(e)); return None
        recent.add(path); recent.save(default_config_path())
        return add_tab(doc)

    def close_tab(tab=None, confirm=True):
        tab = tab or current()
        if not tab:
            return True
        if confirm and tab.doc.dirty:
            ans = messagebox.askyesnocancel("未保存", f"“{tab.doc.title}”未保存，先保存吗？")
            if ans is None:
                return False
            if ans and not do_save(tab):
                return False
        notebook.forget(tab.frame); state["tabs"].remove(tab)
        update_status(); return True

    # ---------- 文件操作 ----------
    def do_new():
        add_tab(Document(text=""))

    def do_open_file():
        p = filedialog.askopenfilename(title="打开文件")
        if p:
            open_path(p)

    def do_open_folder(folder=None):
        folder = folder or filedialog.askdirectory(title="打开文件夹")
        if not folder:
            return
        state["folder"] = folder
        tree.delete(*tree.get_children())
        nodes = {"": ""}
        for rel, is_dir, _depth in list_tree(folder):
            parent = str(Path(rel).parent) if str(Path(rel).parent) != "." else ""
            label = ("📁 " if is_dir else "📄 ") + Path(rel).name
            nodes[rel] = tree.insert(nodes.get(parent, ""), "end", text=label,
                                     values=(str(Path(folder) / rel), "dir" if is_dir else "file"),
                                     open=_depth < 1)
        status.set(f"已打开文件夹：{folder}")

    def on_tree_select(_e=None):
        sel = tree.selection()
        if not sel:
            return
        vals = tree.item(sel[0], "values")
        if vals and vals[1] == "file":
            open_path(vals[0])
    tree.bind("<<TreeviewSelect>>", on_tree_select)
    tree.bind("<Double-1>", on_tree_select)

    def do_save(tab=None):
        tab = tab or current()
        if not tab:
            return False
        if tab.doc.readonly:
            messagebox.showwarning("只读", "只读文档不能保存"); return False
        if not tab.doc.path:
            return do_save_as(tab)
        tab.doc.text = tab.text.get("1.0", "end-1c")
        save_file(tab.doc); refresh_title(tab); update_status(tab)
        status.set(f"已保存 {tab.doc.path}"); return True

    def do_save_as(tab=None):
        tab = tab or current()
        if not tab:
            return False
        p = filedialog.asksaveasfilename(title="另存为", defaultextension=".txt")
        if not p:
            return False
        tab.doc.text = tab.text.get("1.0", "end-1c")
        try:
            save_file(tab.doc, p)
        except OverwriteRefused:
            if not messagebox.askyesno("确认覆盖", f"目标已存在，覆盖吗？\n{p}"):
                status.set("已取消另存（未覆盖）"); return False
            save_file(tab.doc, p, confirm_overwrite=True)
        recent.add(p); recent.save(default_config_path())
        refresh_title(tab); apply_highlight(tab); update_status(tab); return True

    # ---------- 查找 / 替换 / 文件夹搜索 ----------
    def find_dialog(replace=False):
        tab = current()
        if not tab:
            return
        win = tk.Toplevel(root); win.title("查找替换" if replace else "查找")
        q, r = tk.StringVar(), tk.StringVar()
        case = tk.BooleanVar(value=False)
        ttk.Label(win, text="查找").grid(row=0, column=0, padx=6, pady=4)
        e = ttk.Entry(win, textvariable=q, width=36); e.grid(row=0, column=1); e.focus_set()
        if replace:
            ttk.Label(win, text="替换为").grid(row=1, column=0, padx=6, pady=4)
            ttk.Entry(win, textvariable=r, width=36).grid(row=1, column=1)
        ttk.Checkbutton(win, text="区分大小写", variable=case).grid(row=2, column=1, sticky="w")
        info = tk.StringVar(); ttk.Label(win, textvariable=info).grid(row=3, column=1, sticky="w")

        def do_find():
            text = tab.text.get("1.0", "end-1c")
            hits = find_all(text, q.get(), case.get())
            tab.text.tag_remove("sel", "1.0", "end")
            for s, e_ in hits:
                tab.text.tag_add("sel", f"1.0+{s}c", f"1.0+{e_}c")
            if hits:
                reveal(tab, text[:hits[0][0]].count("\n") + 1)
                tab.text.mark_set("insert", f"1.0+{hits[0][0]}c"); tab.text.see("insert")
            info.set(f"共 {len(hits)} 处")

        def do_replace_all():
            if tab.doc.readonly:
                info.set("只读，不能替换"); return
            text = tab.text.get("1.0", "end-1c")
            new, n = replace_all(text, q.get(), r.get(), case.get())
            tab.text.delete("1.0", "end"); tab.text.insert("1.0", new)
            info.set(f"已替换 {n} 处")
        ttk.Button(win, text="查找全部", command=do_find).grid(row=4, column=1, sticky="w", pady=6)
        if replace:
            ttk.Button(win, text="全部替换", command=do_replace_all).grid(row=4, column=1, sticky="e", pady=6)

    def folder_search_dialog():
        folder = state["folder"] or filedialog.askdirectory(title="选择要搜索的文件夹")
        if not folder:
            return
        state["folder"] = folder
        win = tk.Toplevel(root); win.title("文件夹内搜索"); win.geometry("760x420")
        q = tk.StringVar()
        top = ttk.Frame(win); top.pack(fill="x", padx=6, pady=6)
        ttk.Entry(top, textvariable=q, width=40).pack(side="left")
        lst = tk.Listbox(win); lst.pack(fill="both", expand=True, padx=6, pady=6)
        themed.append(lst); style_widgets()
        hits = []

        def run():
            hits.clear(); lst.delete(0, "end")
            for h in search_in_folder(folder, q.get()):
                hits.append(h)
                lst.insert("end", f"{Path(h.path).name}:{h.line}:{h.col}  {h.preview}")
            status.set(f"文件夹搜索：{len(hits)} 处")

        def jump(_e=None):
            if lst.curselection():
                h = hits[lst.curselection()[0]]
                tab = open_path(h.path)
                if tab:
                    reveal(tab, h.line)
                    tab.text.mark_set("insert", f"{h.line}.{h.col - 1}")
                    tab.text.see("insert"); update_status(tab)
        ttk.Button(top, text="搜索", command=run).pack(side="left", padx=4)
        lst.bind("<Double-1>", jump)

    def symbols_dialog():
        tab = current()
        if not tab:
            return
        syms = extract_symbols(tab.text.get("1.0", "end-1c"), tab.doc.language)
        win = tk.Toplevel(root); win.title("符号列表（双击跳转）"); win.geometry("520x380")
        lst = tk.Listbox(win); lst.pack(fill="both", expand=True, padx=8, pady=8)
        themed.append(lst); style_widgets()
        for x in syms:
            lst.insert("end", f"{'  ' * x.level}{x.kind} {x.name}    第{x.line}行")
        if not syms:
            lst.insert("end", "（当前语言无符号：支持 Python/JS/Markdown）")

        def jump(_e=None):
            if lst.curselection() and syms:
                x = syms[lst.curselection()[0]]
                reveal(tab, x.line)
                tab.text.mark_set("insert", f"{x.line}.{x.col - 1}")
                tab.text.see("insert"); update_status(tab); win.destroy()
        lst.bind("<Double-1>", jump)

    def replace_folder_dialog():
        folder = state["folder"] or filedialog.askdirectory(title="选择要替换的文件夹")
        if not folder:
            return
        state["folder"] = folder
        win = tk.Toplevel(root); win.title("文件夹内替换（先预览）"); win.geometry("680x420")
        q, r = tk.StringVar(), tk.StringVar()
        top = ttk.Frame(win); top.pack(fill="x", padx=6, pady=6)
        ttk.Label(top, text="查找").pack(side="left")
        ttk.Entry(top, textvariable=q, width=24).pack(side="left", padx=4)
        ttk.Label(top, text="替换为").pack(side="left")
        ttk.Entry(top, textvariable=r, width=24).pack(side="left", padx=4)
        lst = tk.Listbox(win); lst.pack(fill="both", expand=True, padx=6, pady=6)
        themed.append(lst); style_widgets()

        def preview():
            lst.delete(0, "end")
            try:
                res = replace_in_folder(folder, q.get(), r.get())
            except ValueError as e:
                lst.insert("end", f"错误：{e}"); return None
            for f in res["files"]:
                lst.insert("end", f"{f['path']}: {f['count']} 处")
            lst.insert("end", f"预览共 {res['total']} 处（尚未写盘）")
            return res

        def apply():
            res = preview()
            if not res or not res["total"]:
                return
            if not messagebox.askyesno("确认替换",
                                       f"将在 {len(res['files'])} 个文件替换 {res['total']} 处，确定？"):
                status.set("已取消文件夹替换（未写盘）"); return
            done = replace_in_folder(folder, q.get(), r.get(), apply=True)
            status.set(f"文件夹替换完成：{done['total']} 处 / {len(done['files'])} 个文件")
            win.destroy()
        ttk.Button(top, text="预览", command=preview).pack(side="left", padx=4)
        ttk.Button(top, text="确认替换", command=apply).pack(side="left", padx=4)

    # ---------- 命令面板 / 快速打开 ----------
    def palette(mode):
        win = tk.Toplevel(root)
        win.title("快速打开文件（Ctrl+P）" if mode == "files" else "命令面板（Ctrl+Shift+P）")
        win.geometry("560x380")
        q = tk.StringVar()
        e = ttk.Entry(win, textvariable=q); e.pack(fill="x", padx=8, pady=8); e.focus_set()
        lst = tk.Listbox(win); lst.pack(fill="both", expand=True, padx=8, pady=4)
        themed.append(lst); style_widgets()
        items = []

        def refresh(*_):
            lst.delete(0, "end"); items.clear()
            if mode == "files":
                files = collect_files(state["folder"]) if state["folder"] else recent.existing()
                labels = [str(Path(f).relative_to(state["folder"])) if state["folder"] else f
                          for f in files]
                by_label = dict(zip(labels, files))
                for label in fuzzy_filter(q.get(), labels):
                    items.append(by_label[label]); lst.insert("end", label)
            else:
                for name, action, shortcut in search_commands(q.get()):
                    items.append(action); lst.insert("end", f"{name}    {shortcut}")
            if items:
                lst.selection_set(0)

        def choose(_e=None):
            if not lst.curselection():
                return
            choice = items[lst.curselection()[0]]
            win.destroy()
            if mode == "files":
                open_path(choice)
            else:
                ACTIONS.get(choice, lambda: None)()
        q.trace_add("write", refresh); refresh()
        e.bind("<Return>", choose); lst.bind("<Double-1>", choose)
        e.bind("<Down>", lambda _e: (lst.focus_set(), lst.selection_clear(0, "end"),
                                     lst.selection_set(min(1, len(items) - 1)) if items else None))

    def recent_dialog():
        win = tk.Toplevel(root); win.title("最近文件"); win.geometry("560x320")
        lst = tk.Listbox(win); lst.pack(fill="both", expand=True, padx=8, pady=8)
        themed.append(lst); style_widgets()
        files = recent.existing()
        for f in files:
            lst.insert("end", f)
        lst.bind("<Double-1>", lambda _e: (win.destroy(),
                 open_path(files[lst.curselection()[0]])) if lst.curselection() else None)

    def goto_line():
        tab = current()
        if not tab:
            return
        n = simpledialog.askinteger("跳转到行", "行号：", parent=root, minvalue=1)
        if n:
            reveal(tab, n)
            tab.text.mark_set("insert", f"{n}.0"); tab.text.see("insert"); update_status(tab)

    def toggle_theme():
        state["theme"] = "light" if state["theme"] == "dark" else "dark"
        style_widgets()
        for tab in state["tabs"]:
            style_tab(tab)
        status.set(f"主题：{'深色' if state['theme'] == 'dark' else '浅色'}")

    def set_font(delta):
        state["font"] = clamp_font_size(state["font"] + delta)
        for tab in state["tabs"]:
            style_tab(tab)
        update_status()

    def style_widgets():
        t = theme()
        root.configure(bg=t["bg"])
        for w in themed:
            try:
                w.configure(bg=t["bg"], fg=t["fg"], selectbackground=t["select"])
            except tk.TclError:
                pass


    def _sel_lines(tab):
        try:
            a = int(tab.text.index("sel.first").split(".")[0]); b = int(tab.text.index("sel.last").split(".")[0])
            if tab.text.index("sel.last").endswith(".0") and b > a: b -= 1
            return a, b
        except tk.TclError:
            n = int(tab.text.index("insert").split(".")[0]); return n, n

    def line_op(kind):
        tab = current()
        if not tab or tab.doc.readonly:
            if tab: status.set("只读，不能编辑行")
            return
        a, b = _sel_lines(tab); text = tab.text.get("1.0", "end-1c")
        fn = {"duplicate_line": lambda: duplicate_lines(text, a, b),
              "delete_line": lambda: delete_lines(text, a, b),
              "move_line_up": lambda: move_lines(text, a, b, -1),
              "move_line_down": lambda: move_lines(text, a, b, 1),
              "toggle_comment": lambda: toggle_comment(text, a, b, tab.doc.language),
              "join_lines": lambda: join_lines(text, a, b),
              "sort_lines": lambda: sort_lines(text, a, b),
              "dedupe_lines": lambda: dedupe_lines(text, a, b)}[kind]
        new, na, nb = fn()
        if new == text:
            status.set("无变化（已到边界或当前语言无行注释）"); return
        tab.text.delete("1.0", "end"); tab.text.insert("1.0", new)
        tab.text.mark_set("insert", f"{na}.0"); tab.text.tag_add("sel", f"{na}.0", f"{nb}.end")
        tab.text.see("insert"); sync_gutter(tab); apply_highlight(tab); update_status(tab)

    def tidy_current():
        tab = current()
        if not tab or tab.doc.readonly: return
        text = tab.text.get("1.0", "end-1c"); new = tidy_text(text)
        if new == text: status.set("已很干净：无行尾空格/文末多余空行"); return
        cur = tab.text.index("insert")
        tab.text.delete("1.0", "end"); tab.text.insert("1.0", new)
        tab.text.mark_set("insert", cur); sync_gutter(tab); apply_highlight(tab)
        status.set("已清理行尾空格与文末空行（未自动保存）")

    def bookmark_op(kind):
        tab = current()
        if not tab: return
        line = int(tab.text.index("insert").split(".")[0])
        if kind == "toggle_bookmark":
            on = tab.bookmarks.toggle(line); sync_gutter(tab)
            status.set(f"第{line}行书签{'已加 ●' if on else '已取消'}")
        else:
            target = tab.bookmarks.next(line) if kind == "next_bookmark" else tab.bookmarks.prev(line)
            if target is None: status.set("无书签（Ctrl+F2 添加）"); return
            reveal(tab, target)
            tab.text.mark_set("insert", f"{target}.0"); tab.text.see("insert"); update_status(tab)

    def _offset_of(tab, index):
        line, col = (int(x) for x in tab.text.index(index).split("."))
        lines = tab.text.get("1.0", "end-1c").split("\n")
        return sum(len(l) + 1 for l in lines[:line - 1]) + col

    def select_next_word():
        # 单选区版 Ctrl+D：tkinter Text 只有一个 sel，无法真多光标同时编辑；
        # 这里把唯一选区移到下一个同词处（回绕），真多选区在核心函数 + CLI multi。
        tab = current()
        if not tab: return
        text = tab.text.get("1.0", "end-1c")
        try:
            s, e = _offset_of(tab, "sel.first"), _offset_of(tab, "sel.last")
        except tk.TclError:
            s = e = _offset_of(tab, "insert")
        if e <= s:
            w = word_at(text, s)
            if not w:
                status.set("光标处无单词，无法选同词"); return
            s, e = w[0], w[1]
            note = f"已选光标处词「{w[2]}」（单选区版 Ctrl+D，非真多光标）"
        else:
            result = select_next_occurrence(text, [(s, e)])
            if len(result) < 2:
                status.set("该词在文中只有这一处（单选区版 Ctrl+D）"); return
            ns, ne = result[-1]
            note = ("已回绕到第一个同词" if ns < s else "已选下一个同词") \
                   + "（单选区版，非真多光标；多选替换见 CLI multi）"
            s, e = ns, ne
        reveal(tab, text[:s].count("\n") + 1)
        tab.text.tag_remove("sel", "1.0", "end")
        tab.text.tag_add("sel", f"1.0+{s}c", f"1.0+{e}c")
        tab.text.mark_set("insert", f"1.0+{e}c"); tab.text.see("insert")
        tab.text.focus_set(); update_status(tab); status.set(note)

    def fold_op(kind):
        tab = current()
        if not tab:
            return
        ranges = tab_ranges(tab)
        line = int(tab.text.index("insert").split(".")[0])
        if kind == "fold_current":
            tab.folded, target = fold_current(ranges, tab.folded, line)
            note = f"已折叠第{target['start']}–{target['end']}行" if target else "光标处无可折叠区"
        elif kind == "unfold_current":
            tab.folded, target = unfold_current(ranges, tab.folded, line)
            note = f"已展开第{target['start']}–{target['end']}行" if target else "光标处无已折叠区"
        elif kind == "fold_all":
            tab.folded = fold_all(ranges, tab.folded); note = "已全部折叠"
        elif kind == "unfold_all":
            tab.folded = unfold_all(ranges, tab.folded); note = "已全部展开"
        elif kind.startswith("fold_level_"):
            level = int(kind.rsplit("_", 1)[1])
            tab.folded = fold_to_level(ranges, tab.folded, level)
            note = f"已折叠到层级 {level}（该层及更深折叠、更浅展开）"
        elif kind == "fold_regions":
            tab.folded = fold_regions_only(ranges, tab.folded)
            note = "已只折叠 #region 标记区（缩进折叠不动）"
        elif kind == "unfold_regions":
            tab.folded = unfold_regions_only(ranges, tab.folded)
            note = "已只展开 #region 标记区（缩进折叠保留）"
        else:
            return
        apply_folds(tab); update_status(tab)
        status.set(f"{note} · 共折叠 {len(tab.folded)} 区（视图状态，不改文件）")

    def persist_session():
        if smoke:
            return  # 冒烟不写真实用户会话
        tabs = []
        for t in state["tabs"]:
            if t.doc.path:
                ln, col = t.text.index("insert").split(".")
                tabs.append({"path": t.doc.path, "line": int(ln), "col": int(col) + 1})
        active = notebook.index(notebook.select()) if notebook.select() and tabs else 0
        try: save_session(default_config_path().parent / "session.json", tabs, active, state["folder"],
                          settings={"sticky_scroll": state["sticky"]})
        except OSError: pass

    ACTIONS = {"new_file": do_new, "open_file": do_open_file, "open_folder": do_open_folder,
               "save": do_save, "save_as": do_save_as, "close_tab": close_tab,
               "find": lambda: find_dialog(False), "replace": lambda: find_dialog(True),
               "search_folder": folder_search_dialog, "quick_open": lambda: palette("files"),
               "command_palette": lambda: palette("commands"), "toggle_theme": toggle_theme,
               "font_bigger": lambda: set_font(1), "font_smaller": lambda: set_font(-1),
               "recent_files": recent_dialog, "goto_line": goto_line,
               "symbols": symbols_dialog, "replace_folder": replace_folder_dialog,
               "select_all": lambda: current() and current().text.tag_add("sel", "1.0", "end"),
               "duplicate_line": lambda: line_op("duplicate_line"),
               "delete_line": lambda: line_op("delete_line"),
               "move_line_up": lambda: line_op("move_line_up"),
               "move_line_down": lambda: line_op("move_line_down"),
               "toggle_comment": lambda: line_op("toggle_comment"),
               "join_lines": lambda: line_op("join_lines"),
               "sort_lines": lambda: line_op("sort_lines"),
               "dedupe_lines": lambda: line_op("dedupe_lines"),
               "tidy_text": tidy_current,
               "toggle_bookmark": lambda: bookmark_op("toggle_bookmark"),
               "next_bookmark": lambda: bookmark_op("next_bookmark"),
               "prev_bookmark": lambda: bookmark_op("prev_bookmark"),
               "select_next_word": select_next_word,
               "fold_current": lambda: fold_op("fold_current"),
               "unfold_current": lambda: fold_op("unfold_current"),
               "fold_all": lambda: fold_op("fold_all"),
               "unfold_all": lambda: fold_op("unfold_all"),
               "fold_level_1": lambda: fold_op("fold_level_1"),
               "fold_level_2": lambda: fold_op("fold_level_2"),
               "fold_level_3": lambda: fold_op("fold_level_3"),
               "fold_regions": lambda: fold_op("fold_regions"),
               "unfold_regions": lambda: fold_op("unfold_regions"),
               "toggle_sticky": toggle_sticky}

    for parent, label, action in [
            (g_file, "新建", "new_file"), (g_file, "打开文件", "open_file"),
            (g_file, "打开文件夹", "open_folder"), (g_file, "保存", "save"),
            (g_file, "另存为", "save_as"), (g_file, "关闭标签", "close_tab"),
            (g_file, "最近文件", "recent_files"),
            (g_edit, "查找", "find"), (g_edit, "替换", "replace"),
            (g_edit, "文件夹搜索", "search_folder"), (g_edit, "快速打开 Ctrl+P", "quick_open"),
            (g_edit, "命令面板", "command_palette"), (g_edit, "跳转到行", "goto_line"),
            (g_edit, "符号列表", "symbols"), (g_edit, "文件夹替换", "replace_folder"),
            (g_view, "深/浅主题", "toggle_theme"), (g_view, "字号+", "font_bigger"),
            (g_view, "字号-", "font_smaller"), (g_view, "粘性滚动开/关", "toggle_sticky"),
            (g_line, "复制行", "duplicate_line"), (g_line, "上移", "move_line_up"),
            (g_line, "下移", "move_line_down"), (g_line, "注释", "toggle_comment"),
            (g_line, "书签", "toggle_bookmark"), (g_line, "清理空格", "tidy_text"),
            (g_edit, "下一个同词 Ctrl+D", "select_next_word"),
            (g_fold, "折当前块", "fold_current"), (g_fold, "展当前块", "unfold_current"),
            (g_fold, "全部折叠", "fold_all"), (g_fold, "全部展开", "unfold_all"),
            (g_fold, "层级1", "fold_level_1"), (g_fold, "层级2", "fold_level_2"),
            (g_fold, "层级3", "fold_level_3"), (g_fold, "折Regions", "fold_regions"),
            (g_fold, "展Regions", "unfold_regions")]:
        ttk.Button(parent, text=label, command=ACTIONS[action]).pack(side="left", padx=2, pady=4)

    for seq, action in [("<Control-n>", "new_file"), ("<Control-o>", "open_file"),
                        ("<Control-s>", "save"), ("<Control-Shift-S>", "save_as"),
                        ("<Control-w>", "close_tab"), ("<Control-f>", "find"),
                        ("<Control-h>", "replace"), ("<Control-Shift-F>", "search_folder"),
                        ("<Control-p>", "quick_open"), ("<Control-Shift-P>", "command_palette"),
                        ("<Control-g>", "goto_line"), ("<Control-Shift-O>", "symbols"),
                        ("<Control-equal>", "font_bigger"),
                        ("<Control-minus>", "font_smaller"), ("<Control-Shift-D>", "duplicate_line"),
                        ("<Control-Shift-K>", "delete_line"), ("<Alt-Up>", "move_line_up"),
                        ("<Alt-Down>", "move_line_down"), ("<Control-slash>", "toggle_comment"),
                        ("<Control-j>", "join_lines"), ("<Control-F2>", "toggle_bookmark"),
                        ("<F2>", "next_bookmark"), ("<Shift-F2>", "prev_bookmark"), ("<Control-d>", "select_next_word"),
                        # Ctrl+Shift+[ / ]：Shift 后 keysym 因布局为 bracketleft 或 braceleft，两者都绑
                        ("<Control-Shift-bracketleft>", "fold_current"),
                        ("<Control-Shift-braceleft>", "fold_current"),
                        ("<Control-Shift-bracketright>", "unfold_current"),
                        ("<Control-Shift-braceright>", "unfold_current")]:
        root.bind_all(seq, lambda e, a=action: (ACTIONS[a](), "break")[1])
    notebook.bind("<<NotebookTabChanged>>", lambda e: update_status())
    def on_close():
        persist_session()
        if all(close_tab(t) for t in list(state["tabs"])):
            root.destroy()
    root.protocol("WM_DELETE_WINDOW", on_close)

    style_widgets()
    if initial_path and Path(initial_path).is_dir():
        do_open_folder(initial_path)
    elif initial_path:
        open_path(initial_path)
        if Path(initial_path).parent:
            do_open_folder(str(Path(initial_path).parent))
    elif not smoke and load_session(default_config_path().parent / "session.json")["tabs"]:
        sess = load_session(default_config_path().parent / "session.json")
        if sess["folder"]: do_open_folder(sess["folder"])
        for item in sess["tabs"]:
            t = open_path(item["path"])
            if t: t.text.mark_set("insert", f"{item.get('line',1)}.{max(0,item.get('col',1)-1)}")
        if state["tabs"]: notebook.select(state["tabs"][min(sess["active"], len(state["tabs"])-1)].frame)
        status.set(f"已恢复上次会话：{len(state['tabs'])} 个标签")
    else:
        add_tab(Document(text="# 小狗编辑器\n# 打开文件夹或按 Ctrl+P 快速打开文件，Ctrl+Shift+P 打开命令面板。\n"))
    if smoke:
        state["sticky"] = True  # 冒烟不受真实用户会话开关影响
        root.update_idletasks(); root.update()
        # 冒烟：新建标签、编辑、主题切换、字号、命令模糊搜索
        tab = add_tab(Document(text="def hi():\n    return 42\n", language="python"))
        tab.text.insert("end", "# edit\n"); root.update()
        toggle_theme(); toggle_theme(); set_font(1); set_font(-1)
        line_op("duplicate_line"); line_op("toggle_comment"); bookmark_op("toggle_bookmark")
        bookmark_op("next_bookmark"); tidy_current(); root.update()
        tab.text.mark_set("insert", "1.0"); select_next_word(); select_next_word(); root.update()
        assert search_commands("书签") and search_commands("同词"), "命令面板新命令失败"
        assert search_commands("折叠") and search_commands("region"), "命令面板折叠命令失败"
        # 折叠冒烟：嵌套函数全折/全展，elide tag 真隐藏、文本逐字不变、行号栏标记
        import hashlib, tempfile
        src = ("#region 区\ndef a():\n    if x:\n        y = 1\n    return y\n"
               "def b():\n    pass\n#endregion\n")
        ftab = add_tab(Document(text=src, language="python")); root.update()
        before = hashlib.sha256(ftab.text.get("1.0", "end-1c").encode()).hexdigest()
        fold_op("fold_all"); root.update()
        elided = ftab.text.tag_ranges("folded")
        assert elided, "全折后应有 elide tag 范围"
        assert ftab.text.bbox("1.0")[2] > 0, "折叠首行应可见"
        assert ftab.text.bbox("4.0")[2] == 0, "被折叠行应真隐藏（bbox 宽为 0）"
        assert ftab.text.count("1.0", "end", "displaylines")[0] == 2, "全折后只剩首行+末空行"
        assert "▸" in ftab.gutter.get("1.0", "end-1c"), "行号栏应显示 ▸"
        assert ftab.text.get("1.0", "end-1c") == src, "折叠不得改文本"
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "folded.py"
            ftab.doc.text = ftab.text.get("1.0", "end-1c")
            save_file(ftab.doc, str(out))
            assert hashlib.sha256(out.read_bytes()).hexdigest() == before, "折叠后保存哈希应不变"
        fold_op("unfold_all"); root.update()
        assert not ftab.text.tag_ranges("folded"), "全展后 elide 应清空"
        assert "▾" in ftab.gutter.get("1.0", "end-1c"), "行号栏应显示 ▾"
        # 折当前块（光标在 if 行）+ 跳转被折行自动展开
        ftab.text.mark_set("insert", "3.0"); fold_op("fold_current"); root.update()
        assert ftab.folded, "折当前块应产生折叠"
        reveal(ftab, 4); root.update()
        assert not ftab.folded, "跳转到被折行应自动展开"
        # 行号栏点击第2行 ▾ 真折叠、再点 ▸ 真展开（event_generate 真发事件）
        gx, gy, _gw, gh = ftab.gutter.bbox("2.0")
        ftab.gutter.event_generate("<Button-1>", x=gx + 2, y=gy + gh // 2); root.update()
        assert (2, 5) in ftab.folded, "行号栏点击应折叠 def a"
        gx, gy, _gw, gh = ftab.gutter.bbox("2.0")
        ftab.gutter.event_generate("<Button-1>", x=gx + 2, y=gy + gh // 2); root.update()
        assert not ftab.folded, "行号栏再点应展开"
        # Ctrl+Shift+[ 快捷键真发（braceleft keysym）折当前块
        ftab.text.focus_set(); ftab.text.mark_set("insert", "3.0"); root.update()
        ftab.text.event_generate("<Control-Shift-braceleft>"); root.update()
        assert (3, 4) in ftab.folded, "Ctrl+Shift+[ 应折叠当前块"
        ftab.text.event_generate("<Control-Shift-braceright>"); root.update()
        assert not ftab.folded, "Ctrl+Shift+] 应展开当前块"
        print("GUI fold smoke OK: elide ranges =", len(elided) // 2)
        # 粘性滚动冒烟：嵌套作用域栏出现（外层在前）、点击跳回、开关隐藏、顶层隐藏
        assert search_commands("粘性"), "命令面板应有粘性滚动开关"
        stab = add_tab(Document(text="class A:\n    def m(self):\n        x = 1\n        return x\n\ny = 2\n",
                                language="python"))
        stab.text.mark_set("insert", "4.0"); update_status(stab); root.update()
        assert stab.sticky_bar.winfo_ismapped(), "嵌套作用域时粘性栏应出现"
        labels = [w.cget("text").strip() for w in stab.sticky_labels]
        assert labels == ["class A:", "def m(self):"], f"作用域链外层在前，实际 {labels}"
        stab.sticky_labels[0].event_generate("<Button-1>"); root.update()
        assert stab.text.index("insert").startswith("1."), "点击外层应跳回第1行"
        stab.text.mark_set("insert", "4.0"); update_status(stab); root.update()
        toggle_sticky(); root.update()
        assert not stab.sticky_bar.winfo_ismapped(), "关闭开关后粘性栏应隐藏"
        toggle_sticky(); root.update()
        assert stab.sticky_bar.winfo_ismapped(), "重新开启后粘性栏应恢复"
        stab.text.mark_set("insert", "6.0"); update_status(stab); root.update()
        assert not stab.sticky_bar.winfo_ismapped(), "顶层无作用域时粘性栏应隐藏不占高"
        # 折叠状态下作用域判定不崩：全折后光标放被折行内再刷新
        stab.text.mark_set("insert", "4.0"); fold_op("fold_all"); root.update()
        update_status(stab); root.update()
        assert stab.sticky_bar.winfo_ismapped(), "折叠状态下粘性栏判定不应崩且仍显示"
        fold_op("unfold_all"); root.update()
        print("GUI sticky smoke OK: labels =", labels)
        root.destroy()
        print("GUI smoke OK")
        return 0
    root.mainloop()
    return 0
