"""CLI：open / search / demo（--gui 启动图形界面）。"""
import argparse, sys, tempfile
from pathlib import Path
from .core import (VERSION, open_file, save_file, search_in_folder, tokenize,
                   find_all, replace_all, fuzzy_filter, list_tree, LargeFileError,
                   extract_symbols, replace_in_folder, bracket_pairs)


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
    p = sub.add_parser("replace-folder", help="文件夹内替换（默认预览，--apply 才写盘）")
    p.add_argument("folder"); p.add_argument("query"); p.add_argument("replacement")
    p.add_argument("--case", action="store_true"); p.add_argument("--regex", action="store_true")
    p.add_argument("--apply", action="store_true", help="确认后真写盘（默认只预览）")
    sub.add_parser("demo", help="自检演示：打开/编辑/保存/搜索/模糊匹配/符号/括号")
    args = ap.parse_args(argv)
    if args.cmd == "demo":
        return _demo()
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
