"""CLI：open / search / demo（--gui 启动图形界面）。"""
import argparse, json, sys, tempfile
from pathlib import Path
from .core import (VERSION, open_file, save_file, search_in_folder, tokenize,
                   find_all, replace_all, fuzzy_filter, list_tree, LargeFileError,
                   extract_symbols, sticky_context, replace_in_folder, bracket_pairs, tidy_text, duplicate_lines, toggle_comment,
                   find_occurrences, apply_to_selections, offset_to_line_col,
                   fold_ranges, fold_at, fold_level, collapsed_view)


def _demo():
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "main.py").write_text('# 示例\ndef hello(name):\n    return f"hi {name}"  # 42\n',
                                      encoding="utf-8")
        (root / "data.json").write_text('{"name": "puppy", "count": 3, "ok": true}\n', encoding="utf-8")
        (root / ".git").mkdir(); (root / ".git" / "config").write_text("secret", encoding="utf-8")
        print("文件树（.git 应被忽略）:", [r for r, d, _ in list_tree(root)])
        doc = open_file(root / "main.py")
        print(f"打开 main.py：{len(doc.text)} 字符，语言={doc.language}")
        toks = tokenize(doc.text, doc.language)
        print("高亮分词:", [(t.kind, t.text) for t in toks])
        print("查找 hello:", find_all(doc.text, "hello"))
        new, n = replace_all(doc.text, "hello", "你好")
        doc.set_text(new); save_file(doc)
        print(f"替换 {n} 处并保存，未保存标记={doc.dirty}")
        hits = search_in_folder(root, "puppy")
        print("文件夹搜索 puppy:", [(Path(h.path).name, h.line, h.preview) for h in hits])
        print("Ctrl+P 模糊 'mnpy':", fuzzy_filter("mnpy", ["main.py", "data.json", "readme.md"]))
        print("符号列表:", [(x.kind, x.name, x.line) for x in extract_symbols("# 示例\ndef hello(name):\n    pass\n", "python")])
        print("彩虹括号:", bracket_pairs("f(x[0], {1:2})", "python"))
        prev = replace_in_folder(root, "puppy", "小狗")
        print(f"文件夹替换预览（不写盘）: 共 {prev['total']} 处，文件 {len(prev['files'])} 个")
    print("行操作:", duplicate_lines("a\nb\n",1), toggle_comment("x=1\n",1,1,"python"))
    print("清理空格:", repr(tidy_text("a  \n\n\n")))
    from .core import select_all_occurrences
    _t = "cat category cat Cat\n"
    _sels = select_all_occurrences(_t, "cat")
    print("同词多选（整词/大小写敏感）:", _sels,
          "多选替换:", apply_to_selections(_t, _sels, "dog")[0].strip())
    _ft = "def a():\n    if x:\n        y = 1\n    return y\n"
    print("代码折叠:", [(r["start"], r["end"], r["level"]) for r in fold_ranges(_ft)],
          "折叠预览:", collapsed_view(_ft, fold_ranges(_ft)).strip().splitlines()[0])
    print("demo OK")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="puppy-editor", description="小狗编辑器（无广告/会员）")
    ap.add_argument("--version", action="version", version=f"puppy-editor {VERSION}")
    ap.add_argument("--gui", action="store_true", help="启动图形界面")
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("open", help="打开文件（默认打印摘要，--gui 进界面）")
    p.add_argument("path"); p.add_argument("--gui", action="store_true")
    p.add_argument("--readonly-large", action="store_true", help="大文件只读打开")
    p = sub.add_parser("search", help="文件夹内搜索")
    p.add_argument("folder"); p.add_argument("query")
    p.add_argument("--case", action="store_true"); p.add_argument("--regex", action="store_true")
    p = sub.add_parser("symbols", help="符号/函数列表（py/js/md）")
    p.add_argument("path")
    p = sub.add_parser("sticky", help="粘性上下文：某行所在作用域链（VS Code Sticky Scroll）")
    p.add_argument("path"); p.add_argument("line", type=int); p.add_argument("--max", type=int, default=5)
    p = sub.add_parser("replace-folder", help="文件夹内替换（默认预览，--apply 才写盘）")
    p.add_argument("folder"); p.add_argument("query"); p.add_argument("replacement")
    p.add_argument("--case", action="store_true"); p.add_argument("--regex", action="store_true")
    p.add_argument("--apply", action="store_true", help="确认后真写盘（默认只预览）")
    p = sub.add_parser("tidy", help="清理行尾空格/文末空行（默认预览，--apply 写盘）")
    p.add_argument("path"); p.add_argument("--apply", action="store_true")
    p = sub.add_parser("multi", help="同词多选：列出全部出现；--replace 预览多选替换（默认不写盘，--apply 才写并保编码）")
    p.add_argument("path"); p.add_argument("word")
    p.add_argument("--replace", default=None, help="多选区同时替换为此文本（可为空串=删除）")
    p.add_argument("--literal", action="store_true", help="字面子串口径（默认整词：cat 不选 category）")
    p.add_argument("--ignore-case", action="store_true", help="忽略大小写（默认大小写敏感）")
    p.add_argument("--limit", type=int, default=None, help="只选前 N 处（逐个添加的前 N 个）")
    p.add_argument("--skip", default=None, help="跳过的出现序号，逗号分隔 1 起（如 2,4）")
    p.add_argument("--apply", action="store_true", help="确认后真写盘并保留原编码（默认只预览）")
    p = sub.add_parser("folds", help="代码折叠区：缩进折叠 + #region 标记（学 VS Code，未闭合 region 明示警告）")
    p.add_argument("path")
    p.add_argument("--level", type=int, default=None, help="只看/只折该层级（学 Ctrl+K Ctrl+2）")
    p.add_argument("--at", type=int, default=None, help="光标行所在最内层折叠区")
    p.add_argument("--collapsed", action="store_true", help="输出折叠后预览文本（不改原文件）")
    p.add_argument("--tab-width", type=int, default=4)
    p.add_argument("--json", action="store_true", help="JSON 输出（含 warnings）")
    sub.add_parser("demo", help="自检演示：打开/编辑/保存/搜索/模糊匹配/符号/括号")
    args = ap.parse_args(argv)
    if args.cmd == "demo":
        return _demo()
    if args.cmd == "multi":
        if not args.word:
            print("词不能为空", file=sys.stderr); return 2
        if args.apply and args.replace is None:
            print("--apply 需配合 --replace", file=sys.stderr); return 2
        if args.limit is not None and args.limit < 1:
            print("--limit 至少为 1", file=sys.stderr); return 2
        try:
            skip = {int(x) for x in args.skip.split(",") if x.strip()} if args.skip else set()
        except ValueError:
            print("--skip 应为逗号分隔的序号，如 2,4", file=sys.stderr); return 2
        try: doc = open_file(args.path)
        except Exception as e: print(f"打开失败：{e}", file=sys.stderr); return 2
        occ = find_occurrences(doc.text, args.word, whole_word=not args.literal,
                               case_sensitive=not args.ignore_case)
        mode = f"{'字面子串' if args.literal else '整词'}、{'忽略大小写' if args.ignore_case else '大小写敏感'}"
        chosen = [(i + 1, o) for i, o in enumerate(occ)]
        if args.limit is not None:
            chosen = chosen[:args.limit]
        chosen = [(i, o) for i, o in chosen if i not in skip]
        lines = doc.text.splitlines()
        for i, (s, _e) in chosen:
            line, col = offset_to_line_col(doc.text, s)
            print(f"#{i} 第{line}行:{col} {lines[line - 1].strip()[:120] if lines else ''}")
        print(f"「{args.word}」共 {len(occ)} 处（{mode}），已选 {len(chosen)} 处"
              + (f"，跳过序号 {sorted(skip)}" if skip else ""))
        if args.replace is None:
            return 0
        if not chosen:
            print("无已选出现，未做替换"); return 0
        new, _sels = apply_to_selections(doc.text, [o for _i, o in chosen], args.replace)
        new_lines = new.splitlines()
        shown = 0
        for ln in sorted({offset_to_line_col(doc.text, s)[0] for _i, (s, _e) in chosen}):
            if shown >= 20:
                print("……（更多行省略）"); break
            before = lines[ln - 1] if ln <= len(lines) else ""
            after = new_lines[ln - 1] if ln <= len(new_lines) else ""
            if before != after:
                print(f"第{ln}行: {before.strip()[:100]}  ->  {after.strip()[:100]}"); shown += 1
        if args.apply:
            doc.set_text(new); save_file(doc)
            print(f"已多选替换 {len(chosen)} 处并保存（{doc.encoding}）：{doc.path}")
        else:
            print(f"预览：将多选替换 {len(chosen)} 处（未写盘，加 --apply 执行）")
        return 0
    if args.cmd == "folds":
        if args.level is not None and args.level < 1:
            print("--level 至少为 1", file=sys.stderr); return 2
        if args.at is not None and args.at < 1:
            print("--at 行号至少为 1", file=sys.stderr); return 2
        if args.tab_width < 1:
            print("--tab-width 至少为 1", file=sys.stderr); return 2
        try: doc = open_file(args.path)
        except Exception as e: print(f"打开失败：{e}", file=sys.stderr); return 2
        all_ranges = fold_ranges(doc.text, tab_width=args.tab_width)
        shown = list(all_ranges)
        if args.level is not None:
            shown = fold_level(all_ranges, args.level)
        at_range = fold_at(all_ranges, args.at) if args.at is not None else None
        if args.at is not None:
            shown = [at_range] if at_range else []
        collapsed = collapsed_view(doc.text, shown) if args.collapsed else None
        if args.json:
            payload = {"path": str(doc.path), "language": doc.language,
                       "encoding": doc.encoding, "ranges": shown,
                       "warnings": all_ranges.warnings}
            if collapsed is not None:
                payload["collapsed"] = collapsed
            print(json.dumps(payload, ensure_ascii=False, indent=2))
            return 0
        for w in all_ranges.warnings:
            print(f"警告：{w['message']}")
        if args.at is not None and not at_range:
            print(f"第{args.at}行不在任何折叠区内")
        for r in shown:
            label = f"region「{r['name']}」" if r["kind"] == "region" else "缩进"
            print(f"{'  ' * (r['level'] - 1)}第{r['start']}-{r['end']}行 "
                  f"层级{r['level']} {label} 隐藏{r['end'] - r['start']}行: {r['preview']}")
        scope = (f"第{args.at}行最内层" if args.at is not None
                 else f"层级{args.level}" if args.level is not None else "全部")
        print(f"共 {len(shown)} 个折叠区（{scope}；文件共 {len(all_ranges)} 个，"
              f"警告 {len(all_ranges.warnings)} 条，语言={doc.language} 编码={doc.encoding}）")
        if collapsed is not None:
            print("--- 折叠预览（未改原文件）---")
            print(collapsed, end="" if collapsed.endswith("\n") else "\n")
        return 0
    if args.cmd == "tidy":
        try: doc = open_file(args.path)
        except Exception as e: print(f"打开失败：{e}", file=sys.stderr); return 2
        new = tidy_text(doc.text)
        if new == doc.text: print("已很干净，无需清理"); return 0
        if args.apply:
            doc.set_text(new); save_file(doc); print(f"已清理并保存（{doc.encoding}）：{doc.path}")
        else: print(f"预览：将清理 {len(doc.text)-len(new)} 字符（未写盘，加 --apply 执行）")
        return 0
    if args.cmd == "symbols":
        try:
            doc = open_file(args.path)
        except Exception as e:
            print(f"打开失败：{e}", file=sys.stderr); return 2
        syms = extract_symbols(doc.text, doc.language)
        for x in syms:
            print(f"{'  ' * x.level}{x.kind} {x.name}  第{x.line}行")
        print(f"共 {len(syms)} 个符号（语言={doc.language} 编码={doc.encoding}）")
        return 0
    if args.cmd == "sticky":
        try: doc = open_file(args.path)
        except Exception as e: print(f"打开失败：{e}", file=sys.stderr); return 2
        ctx = sticky_context(doc.text, args.line, doc.language, args.max)
        for x in ctx: print(f"第{x['line']}行 {x['kind']} {x['name']}: {x['text']}")
        print(f"共 {len(ctx)} 层作用域" if ctx else "顶层，无粘性上下文")
        return 0
    if args.cmd == "replace-folder":
        try:
            r = replace_in_folder(args.folder, args.query, args.replacement,
                                  args.case, args.regex, apply=args.apply)
        except ValueError as e:
            print(f"替换失败：{e}", file=sys.stderr); return 2
        for f in r["files"]:
            print(f"{f['path']}: {f['count']} 处")
        print(f"{'已替换' if r['applied'] else '预览（未写盘，加 --apply 执行）'}："
              f"共 {r['total']} 处，{len(r['files'])} 个文件")
        return 0
    if args.cmd == "search":
        hits = search_in_folder(args.folder, args.query, args.case, args.regex)
        for h in hits:
            print(f"{h.path}:{h.line}:{h.col}: {h.preview}")
        print(f"共 {len(hits)} 处")
        return 0
    if args.cmd == "open" and not args.gui:
        try:
            doc = open_file(args.path, readonly_large=args.readonly_large)
        except LargeFileError as e:
            print(f"大文件保护：{e}（加 --readonly-large 只读打开）", file=sys.stderr); return 2
        except (OSError, Exception) as e:
            print(f"打开失败：{e}", file=sys.stderr); return 2
        lines = doc.text.splitlines()
        print(f"{doc.path}  语言={doc.language} 编码={doc.encoding} 行数={len(lines)} 字符={len(doc.text)} 只读={doc.readonly}")
        print("\n".join(lines[:20]))
        return 0
    from .gui import run_gui
    initial = args.path if args.cmd == "open" else None
    return run_gui(initial_path=initial)


if __name__ == "__main__":
    raise SystemExit(main())
