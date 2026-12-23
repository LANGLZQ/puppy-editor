"""tkinter GUI：文件树 | 多标签编辑（行号+高亮）| 状态栏。分组工具栏，深浅一致。"""
import tkinter as tk
from pathlib import Path
from tkinter import ttk, messagebox, filedialog, simpledialog
from .core import (VERSION, Document, open_file, save_file, list_tree, collect_files,
                   tokenize, find_all, replace_all, search_in_folder, fuzzy_filter,
                   search_commands, RecentFiles, default_config_path, clamp_font_size,
                   bracket_pairs, extract_symbols, replace_in_folder,
                   THEMES, LargeFileError, BinaryFileError, OverwriteRefused)


class Tab:
    def __init__(self, frame, doc, text, gutter):
        self.frame, self.doc, self.text, self.gutter = frame, doc, text, gutter


def run_gui(initial_path=None, smoke=False):
    root = tk.Tk()
    root.title(f"小狗编辑器 v{VERSION}")
    root.geometry("1180x720")
    state = {"folder": None, "theme": "dark", "font": 12, "tabs": []}
    recent = RecentFiles.load(default_config_path())
    status = tk.StringVar(value="就绪")
    themed = []  # (widget, role) role: text|list|tree

    # ---------- 布局：工具栏(分组) / 主区(树+标签) / 状态栏 ----------
    bar = ttk.Frame(root); bar.pack(fill="x", padx=6, pady=4)

    def group(title):
        f = ttk.LabelFrame(bar, text=title); f.pack(side="left", padx=4, pady=2, fill="y"); return f

    g_file, g_edit, g_view = group("文件"), group("编辑/查找"), group("视图")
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
                   f"{'未保存' if tab.doc.dirty else '已保存'}{' · 只读' if tab.doc.readonly else ''}")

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

    def sync_gutter(tab):
        lines = int(tab.text.index("end-1c").split(".")[0])
        tab.gutter.configure(state="normal")
        tab.gutter.delete("1.0", "end")
        tab.gutter.insert("1.0", "\n".join(str(i) for i in range(1, lines + 1)))
        tab.gutter.configure(state="disabled")
        tab.gutter.yview_moveto(tab.text.yview()[0])

    def style_tab(tab):
        t = theme()
        for w, bg, fg in ((tab.text, t["bg"], t["fg"]), (tab.gutter, t["gutter_bg"], t["gutter_fg"])):
            w.configure(bg=bg, fg=fg, font=font(), insertbackground=t["fg"],
                        selectbackground=t["select"])
        apply_highlight(tab); sync_gutter(tab)

    def add_tab(doc):
        for tab in state["tabs"]:  # 已打开则切换
            if doc.path and tab.doc.path == doc.path:
                notebook.select(tab.frame); return tab
        frame = ttk.Frame(notebook)
        gutter = tk.Text(frame, width=5, padx=4, takefocus=0, state="disabled", wrap="none")
        gutter.pack(side="left", fill="y")
        yscroll = ttk.Scrollbar(frame, orient="vertical")
        text = tk.Text(frame, wrap="none", undo=True, yscrollcommand=yscroll.set,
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
        tab = Tab(frame, doc, text, gutter)
        state["tabs"].append(tab)
        notebook.add(frame, text=doc.title)
        notebook.select(frame)

        def on_modified(_e=None, tab=tab):
            if tab.text.edit_modified():
                if not tab.doc.readonly:
                    tab.doc.text = tab.text.get("1.0", "end-1c")
                    tab.doc.dirty = True
                refresh_title(tab); sync_gutter(tab); update_status(tab)
                tab.text.after(300, lambda: apply_highlight(tab))
                tab.text.edit_modified(False)
        text.bind("<<Modified>>", on_modified)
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

    ACTIONS = {"new_file": do_new, "open_file": do_open_file, "open_folder": do_open_folder,
               "save": do_save, "save_as": do_save_as, "close_tab": close_tab,
               "find": lambda: find_dialog(False), "replace": lambda: find_dialog(True),
               "search_folder": folder_search_dialog, "quick_open": lambda: palette("files"),
               "command_palette": lambda: palette("commands"), "toggle_theme": toggle_theme,
               "font_bigger": lambda: set_font(1), "font_smaller": lambda: set_font(-1),
               "recent_files": recent_dialog, "goto_line": goto_line,
               "symbols": symbols_dialog, "replace_folder": replace_folder_dialog,
               "select_all": lambda: current() and current().text.tag_add("sel", "1.0", "end")}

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
            (g_view, "字号-", "font_smaller")]:
        ttk.Button(parent, text=label, command=ACTIONS[action]).pack(side="left", padx=2, pady=4)

    for seq, action in [("<Control-n>", "new_file"), ("<Control-o>", "open_file"),
                        ("<Control-s>", "save"), ("<Control-Shift-S>", "save_as"),
                        ("<Control-w>", "close_tab"), ("<Control-f>", "find"),
                        ("<Control-h>", "replace"), ("<Control-Shift-F>", "search_folder"),
                        ("<Control-p>", "quick_open"), ("<Control-Shift-P>", "command_palette"),
                        ("<Control-g>", "goto_line"), ("<Control-Shift-O>", "symbols"),
                        ("<Control-equal>", "font_bigger"),
                        ("<Control-minus>", "font_smaller")]:
        root.bind_all(seq, lambda e, a=action: (ACTIONS[a](), "break")[1])
    notebook.bind("<<NotebookTabChanged>>", lambda e: update_status())
    root.protocol("WM_DELETE_WINDOW", lambda: root.destroy()
                  if all(close_tab(t) for t in list(state["tabs"])) else None)

    style_widgets()
    if initial_path and Path(initial_path).is_dir():
        do_open_folder(initial_path)
    elif initial_path:
        open_path(initial_path)
        if Path(initial_path).parent:
            do_open_folder(str(Path(initial_path).parent))
    else:
        add_tab(Document(text="# 小狗编辑器\n# 打开文件夹或按 Ctrl+P 快速打开文件，Ctrl+Shift+P 打开命令面板。\n"))
    if smoke:
        root.update_idletasks(); root.update()
        # 冒烟：新建标签、编辑、主题切换、字号、命令模糊搜索
        tab = add_tab(Document(text="def hi():\n    return 42\n", language="python"))
        tab.text.insert("end", "# edit\n"); root.update()
        toggle_theme(); toggle_theme(); set_font(1); set_font(-1)
        assert search_commands("保存"), "命令面板模糊搜索失败"
        root.destroy()
        print("GUI smoke OK")
        return 0
    root.mainloop()
    return 0
