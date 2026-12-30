import sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from editorcore.core import *
from editorcore.cli import main as cli_main


class Base(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory(); self.root = Path(self.td.name)
    def tearDown(self):
        self.td.cleanup()
    def w(self, rel, text):
        p = self.root / rel; p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8"); return p


class TestTreeOpenSave(Base):
    def test_tree_ignores_git_and_pyc(self):
        self.w("a.py", "x=1"); self.w(".git/config", "s"); self.w("b.pyc", "x")
        self.w("sub/c.md", "# hi")
        rels = [r for r, d, _ in list_tree(self.root)]
        self.assertIn("a.py", rels); self.assertNotIn(".git", rels)
        self.assertFalse(any(r.endswith(".pyc") for r in rels))
    def test_collect_files(self):
        self.w("a.py", ""); self.w("sub/b.js", "")
        self.assertEqual(len(collect_files(self.root)), 2)
    def test_open_edit_save_roundtrip(self):
        p = self.w("a.py", "print('hi')\n")
        doc = open_file(p); self.assertEqual(doc.language, "python"); self.assertFalse(doc.dirty)
        doc.set_text("print('你好')\n"); self.assertTrue(doc.dirty); self.assertIn("●", doc.title)
        save_file(doc); self.assertFalse(doc.dirty)
        self.assertEqual(p.read_text(encoding="utf-8"), "print('你好')\n")
    def test_save_as_overwrite_refused_then_confirmed(self):
        doc = Document(text="new"); target = self.w("exist.txt", "old")
        with self.assertRaises(OverwriteRefused):
            save_file(doc, str(target))
        self.assertEqual(target.read_text(encoding="utf-8"), "old")
        save_file(doc, str(target), confirm_overwrite=True)
        self.assertEqual(target.read_text(encoding="utf-8"), "new")
    def test_large_file_protection_and_readonly(self):
        p = self.root / "big.txt"; p.write_bytes(b"a" * (MAX_FILE_BYTES + 1))
        with self.assertRaises(LargeFileError):
            open_file(p)
        doc = open_file(p, readonly_large=True)
        self.assertTrue(doc.readonly)
        with self.assertRaises(PermissionError):
            doc.set_text("x")
        with self.assertRaises(PermissionError):
            save_file(doc)
    def test_binary_refused(self):
        p = self.root / "x.bin.txt"; p.write_bytes(b"a\x00b")
        with self.assertRaises(BinaryFileError):
            open_file(p)
    def test_detect_language(self):
        self.assertEqual(detect_language("a.py"), "python")
        self.assertEqual(detect_language("a.json"), "json")
        self.assertEqual(detect_language("a.md"), "markdown")
        self.assertEqual(detect_language("a.unknown"), "text")


class TestHighlight(unittest.TestCase):
    def kinds(self, text, lang):
        return [(t.kind, t.text) for t in tokenize(text, lang)]
    def test_python(self):
        k = self.kinds('def f():  # 注释\n    return "hi" + str(42)\n', "python")
        self.assertIn(("keyword", "def"), k); self.assertIn(("keyword", "return"), k)
        self.assertIn(("comment", "# 注释"), k); self.assertIn(("string", '"hi"'), k)
        self.assertIn(("number", "42"), k)
    def test_python_string_not_comment(self):
        k = self.kinds('x = "# not comment"\n', "python")
        self.assertIn(("string", '"# not comment"'), k)
        self.assertFalse(any(kind == "comment" for kind, _ in k))
    def test_javascript(self):
        k = self.kinds("const x = 1; // c\nlet s = `hi`;\n/* block */", "javascript")
        self.assertIn(("keyword", "const"), k); self.assertIn(("number", "1"), k)
        self.assertTrue(any(kind == "comment" for kind, _ in k))
        self.assertIn(("string", "`hi`"), k)
    def test_json_key_vs_string(self):
        k = self.kinds('{"name": "puppy", "n": 3, "ok": true}', "json")
        self.assertIn(("key", '"name"'), k); self.assertIn(("string", '"puppy"'), k)
        self.assertIn(("number", "3"), k); self.assertIn(("keyword", "true"), k)
    def test_markdown(self):
        k = self.kinds("# 标题\n用 `code` 和 [链接](https://x.y)，共 12 个\n", "markdown")
        self.assertTrue(any(kind == "heading" for kind, _ in k))
        self.assertIn(("string", "`code`"), k)
        self.assertTrue(any(kind == "link" for kind, _ in k))
        self.assertIn(("number", "12"), k)
    def test_tokens_non_overlapping_sorted(self):
        toks = tokenize("def f(): return 1  # x\n", "python")
        for a, b in zip(toks, toks[1:]):
            self.assertLessEqual(a.end, b.start)


class TestFindReplaceFolder(Base):
    def test_find_case(self):
        self.assertEqual(len(find_all("Hello hello", "hello")), 2)
        self.assertEqual(len(find_all("Hello hello", "hello", case_sensitive=True)), 1)
        self.assertEqual(find_all("abc", ""), [])
    def test_find_regex_and_bad_regex(self):
        self.assertEqual(len(find_all("a1 b22", r"\d+", regex=True)), 2)
        with self.assertRaises(ValueError):
            find_all("x", "(", regex=True)
    def test_replace_all(self):
        self.assertEqual(replace_all("foo Foo foo", "foo", "bar"), ("bar bar bar", 3))
        self.assertEqual(replace_all("foo Foo", "foo", "bar", case_sensitive=True), ("bar Foo", 1))
    def test_search_in_folder(self):
        self.w("a.py", "hello world\nsecond hello\n"); self.w("sub/b.md", "say hello\n")
        self.w(".git/x.txt", "hello secret")
        hits = search_in_folder(self.root, "hello")
        self.assertEqual(len(hits), 3)
        a_hits = [h for h in hits if h.path.endswith("a.py")]
        self.assertEqual((a_hits[0].line, a_hits[0].col), (1, 1))
        self.assertEqual(a_hits[1].line, 2)
        self.assertFalse(any(".git" in h.path for h in hits))
    def test_offset_line_col(self):
        self.assertEqual(offset_to_line_col("ab\ncde", 4), (2, 2))


class TestFuzzyRecent(unittest.TestCase):
    def test_fuzzy_match_and_rank(self):
        self.assertIsNotNone(fuzzy_score("mnpy", "main.py"))
        self.assertIsNone(fuzzy_score("xyz", "main.py"))
        got = fuzzy_filter("main", ["domain.txt", "main.py", "readme.md"])
        self.assertEqual(got[0], "main.py")
    def test_fuzzy_empty_query(self):
        self.assertEqual(fuzzy_filter("", ["b.txt", "a.txt"]), ["a.txt", "b.txt"])
    def test_command_palette_search(self):
        self.assertTrue(any(a == "save" for _n, a, _s in search_commands("保存")))
        self.assertTrue(any(a == "quick_open" for _n, a, _s in search_commands("快速")))
        self.assertEqual(search_commands("zzzz不存在"), [])
    def test_recent_dedupe_limit_persist(self):
        with tempfile.TemporaryDirectory() as td:
            r = RecentFiles(limit=3)
            for i in range(5):
                r.add(f"/tmp/{i}.txt")
            r.add("/tmp/4.txt")
            self.assertEqual(r.items[0], "/tmp/4.txt"); self.assertEqual(len(r.items), 3)
            cfg = Path(td) / "recent.json"; r.save(cfg)
            self.assertEqual(RecentFiles.load(cfg).items, r.items)
            self.assertEqual(RecentFiles.load(Path(td) / "nope.json").items, [])
    def test_font_clamp_and_themes(self):
        self.assertEqual(clamp_font_size(100), 32); self.assertEqual(clamp_font_size(1), 8)
        self.assertEqual(set(THEMES["dark"]), set(THEMES["light"]))


class TestCLI(Base):
    def test_demo(self):
        self.assertEqual(cli_main(["demo"]), 0)
    def test_open_and_search(self):
        p = self.w("a.py", "hello\n")
        self.assertEqual(cli_main(["open", str(p)]), 0)
        self.assertEqual(cli_main(["search", str(self.root), "hello"]), 0)
    def test_open_large_cli_refused(self):
        p = self.root / "big.txt"; p.write_bytes(b"a" * (MAX_FILE_BYTES + 1))
        self.assertEqual(cli_main(["open", str(p)]), 2)
        self.assertEqual(cli_main(["open", str(p), "--readonly-large"]), 0)


class TestV110(Base):
    def test_gb18030_open_save_preserves_encoding(self):
        p = self.root / "旧文件.txt"
        p.write_bytes("中文旧文件\n".encode("gb18030"))
        doc = open_file(p)
        self.assertEqual(doc.encoding, "GB18030"); self.assertIn("中文旧文件", doc.text)
        doc.set_text("改后中文\n"); save_file(doc)
        self.assertEqual(p.read_bytes().decode("gb18030"), "改后中文\n")
    def test_utf8_bom_preserved(self):
        p = self.root / "bom.txt"; p.write_bytes(b"\xef\xbb\xbfhello\n")
        doc = open_file(p); self.assertEqual(doc.encoding, "UTF-8-SIG")
        doc.set_text("hi\n"); save_file(doc)
        self.assertTrue(p.read_bytes().startswith(b"\xef\xbb\xbf"))
    def test_bracket_pairs_depth_and_masking(self):
        pairs = bracket_pairs('f(x[0], {"a": (1)})  # (注释', "python")
        by_pos = {p: (d, m) for p, _c, d, m in pairs}
        self.assertEqual(by_pos[1][0], 0); self.assertEqual(by_pos[3][0], 1)
        self.assertIsNotNone(by_pos[1][1])
        self.assertEqual(matching_bracket("a(b)c", 1, "python"), 3)
        # 字符串/注释里的括号不计
        self.assertEqual(bracket_pairs('x = "("  # )', "python"), [])
        self.assertEqual(bracket_pairs("a)b", "python")[0][3], None)
    def test_extract_symbols(self):
        py = extract_symbols("class Dog:\n    def bark(self):\n        pass\nasync def run():\n    pass\n", "python")
        self.assertEqual([(x.kind, x.name, x.line) for x in py],
                         [("class", "Dog", 1), ("function", "bark", 2), ("function", "run", 4)])
        md = extract_symbols("# 标题\n## 小节\n正文\n", "markdown")
        self.assertEqual([(x.name, x.level) for x in md], [("标题", 1), ("小节", 2)])
        js = extract_symbols("function go() {}\nconst add = (a,b) => a+b;\nclass App {}\n", "javascript")
        self.assertEqual([x.name for x in js], ["go", "add", "App"])
    def test_replace_in_folder_preview_then_apply(self):
        self.w("a.py", "hello hello\n"); self.w("sub/b.md", "say hello\n")
        self.w(".git/x.txt", "hello secret")
        prev = replace_in_folder(self.root, "hello", "你好")
        self.assertEqual(prev["total"], 3); self.assertFalse(prev["applied"])
        self.assertIn("hello", (self.root / "a.py").read_text(encoding="utf-8"))  # 预览不写盘
        done = replace_in_folder(self.root, "hello", "你好", apply=True)
        self.assertEqual(done["total"], 3)
        self.assertEqual((self.root / "a.py").read_text(encoding="utf-8"), "你好 你好\n")
        self.assertIn("hello", (self.root / ".git/x.txt").read_text(encoding="utf-8"))
    def test_cli_symbols_and_replace_folder(self):
        p = self.w("a.py", "def hello():\n    pass\n")
        self.assertEqual(cli_main(["symbols", str(p)]), 0)
        self.assertEqual(cli_main(["replace-folder", str(self.root), "hello", "hi"]), 0)
        self.assertIn("hello", p.read_text(encoding="utf-8"))
        self.assertEqual(cli_main(["replace-folder", str(self.root), "hello", "hi", "--apply"]), 0)
        self.assertIn("def hi", p.read_text(encoding="utf-8"))

if __name__ == "__main__":
    unittest.main()

class TestLineOpsSession(unittest.TestCase):
    def test_duplicate_delete_move_bounds(self):
        from editorcore.core import duplicate_lines, delete_lines, move_lines
        self.assertEqual(duplicate_lines("a\nb\n",2),("a\nb\nb\n",3,3))
        self.assertEqual(delete_lines("a\nb\n",1),("b\n",1,1))
        self.assertEqual(move_lines("a\nb\n",1,1,-1),("a\nb\n",1,1))
        self.assertEqual(move_lines("a\nb\nc\n",1,2,1)[0],"c\na\nb\n")
    def test_comment_toggle_indent_blank(self):
        from editorcore.core import toggle_comment
        t,_ ,_=toggle_comment("x=1\n\n  y=2\n",1,3,"python")
        self.assertEqual(t,"# x=1\n\n  # y=2\n")
        self.assertEqual(toggle_comment(t,1,3,"python")[0],"x=1\n\n  y=2\n")
        self.assertEqual(toggle_comment("hi\n",1,1,"markdown")[0],"hi\n")
    def test_join_sort_dedupe_tidy(self):
        from editorcore.core import join_lines, sort_lines, dedupe_lines, tidy_text
        self.assertEqual(join_lines("  hello \n world\n",1)[0],"  hello world\n")
        self.assertEqual(sort_lines("b\nA\n",1,2)[0],"A\nb\n")
        self.assertEqual(dedupe_lines("a\nb\na\n",1,3)[0],"a\nb\n")
        self.assertEqual(tidy_text("a  \nb\t\n\n\n"),"a\nb\n")
        self.assertEqual(tidy_text(""),"")
    def test_bookmarks_wrap(self):
        from editorcore.core import Bookmarks
        b=Bookmarks(); b.toggle(3); b.toggle(9)
        self.assertEqual((b.next(3),b.next(9),b.prev(3)),(9,3,9))
        b.toggle(3); self.assertEqual(b.lines,{9})
    def test_session_roundtrip_skips_missing(self):
        from editorcore.core import save_session, load_session
        with tempfile.TemporaryDirectory() as td:
            f=Path(td)/"a.py"; f.write_text("x=1\n")
            cfg=Path(td)/"s.json"
            save_session(cfg,[{"path":str(f),"line":1,"col":2},{"path":str(Path(td)/"gone.py")}],0,td)
            sess=load_session(cfg)
            self.assertEqual(len(sess["tabs"]),1); self.assertEqual(sess["folder"],td)
            self.assertEqual(load_session(Path(td)/"nope.json")["tabs"],[])
    def test_commands_include_line_ops(self):
        from editorcore.core import search_commands
        self.assertTrue(search_commands("书签")); self.assertTrue(search_commands("复制当前行"))


class TestStickyContext(unittest.TestCase):
    def test_nested_scope_chain_and_top_level(self):
        from editorcore.core import sticky_context
        code = "class A:\n    def m(self):\n        x = 1\n        return x\n\ny = 2\n"
        ctx = sticky_context(code, 4, "python")
        self.assertEqual([c["name"] for c in ctx], ["A", "m"])
        self.assertEqual(sticky_context(code, 6, "python"), [])
        self.assertEqual([c["name"] for c in sticky_context(code, 4, "python", max_lines=1)], ["m"])
    def test_markdown_headings(self):
        from editorcore.core import sticky_context
        md = "# 一\n正文\n## 二\n内容\n# 三\n尾\n"
        self.assertEqual([c["name"] for c in sticky_context(md, 4, "markdown")], ["一", "二"])
        self.assertEqual([c["name"] for c in sticky_context(md, 6, "markdown")], ["三"])


class TestMultiSelection(Base):
    T = "cat category cat Cat cat\n"  # 整词+敏感: cat 在 0,13,21；category/Cat 不算

    def test_occurrences_whole_word_vs_literal_and_case(self):
        from editorcore.core import find_occurrences
        self.assertEqual(find_occurrences(self.T, "cat"), [(0, 3), (13, 16), (21, 24)])
        # 字面口径会误选 category 内的 cat——这正是整词默认要防的
        self.assertEqual(len(find_occurrences(self.T, "cat", whole_word=False)), 4)
        self.assertEqual(len(find_occurrences(self.T, "cat", case_sensitive=False)), 4)
        self.assertEqual(find_occurrences(self.T, ""), [])
        self.assertEqual(find_occurrences("a_cat cat2 _cat cat", "cat"), [(16, 19)])
        # 汉字属 Unicode \w：紧贴汉字的 cat 不算整词（已知口径，需 --literal）
        self.assertEqual(find_occurrences("猫cat狗 cat", "cat"), [(6, 9)])

    def test_word_at(self):
        from editorcore.core import word_at
        self.assertEqual(word_at("hi cat bye", 4), (3, 6, "cat"))   # 词内
        self.assertEqual(word_at("hi cat bye", 6), (3, 6, "cat"))   # 紧贴词尾
        self.assertIsNone(word_at("hi  bye", 3))

    def test_select_next_stepwise_and_wrap(self):
        from editorcore.core import select_next_occurrence
        sels = select_next_occurrence(self.T, cursor=1)        # 先选光标处词
        self.assertEqual(sels, [(0, 3)])
        sels = select_next_occurrence(self.T, sels)
        self.assertEqual(sels, [(0, 3), (13, 16)])
        sels = select_next_occurrence(self.T, sels)
        self.assertEqual(sels, [(0, 3), (13, 16), (21, 24)])
        self.assertEqual(select_next_occurrence(self.T, sels), sels)  # 全选后不再加
        # 从中间开始：加到文末后回绕补文首
        sels = select_next_occurrence(self.T, [(13, 16)])
        sels = select_next_occurrence(self.T, sels)
        self.assertEqual(sels, [(13, 16), (21, 24), (0, 3)])
        self.assertEqual(select_next_occurrence(self.T, sels), sels)
        self.assertEqual(select_next_occurrence("no match", cursor=0, query="cat"), [])

    def test_skip_occurrence(self):
        from editorcore.core import skip_occurrence
        # 已选前两处，跳过最近一处 -> 换成第三处，第一处保留
        self.assertEqual(skip_occurrence(self.T, [(0, 3), (13, 16)]), [(0, 3), (21, 24)])
        # 跳过最后一处回绕到第一处
        self.assertEqual(skip_occurrence(self.T, [(21, 24)]), [(0, 3)])
        # 唯一出现跳不掉，原样返回
        self.assertEqual(skip_occurrence("only cat here", [(5, 8)]), [(5, 8)])
        self.assertEqual(skip_occurrence(self.T, []), [])

    def test_select_all_and_remove_last(self):
        from editorcore.core import select_all_occurrences, remove_last_selection
        self.assertEqual(select_all_occurrences(self.T, "cat"), [(0, 3), (13, 16), (21, 24)])
        self.assertEqual(select_all_occurrences(self.T, cursor=14), [(0, 3), (13, 16), (21, 24)])
        self.assertEqual(select_all_occurrences(self.T, "dog"), [])
        self.assertEqual(remove_last_selection([(0, 3), (13, 16)]), [(0, 3)])
        self.assertEqual(remove_last_selection([]), [])

    def test_normalize_dedupe_merge_intersecting(self):
        from editorcore.core import normalize_selections
        self.assertEqual(normalize_selections([(5, 9), (0, 3), (0, 3), (2, 6)]), [(0, 9)])
        self.assertEqual(normalize_selections([(0, 3), (3, 6)]), [(0, 3), (3, 6)])  # 相接不合并
        self.assertEqual(normalize_selections([(2, 2), (2, 2), (0, 5)]), [(0, 5)])
        with self.assertRaises(ValueError):
            normalize_selections([(3, 2)])
        with self.assertRaises(ValueError):
            normalize_selections([(0, 99)], text_len=10)

    def test_apply_to_selections_offsets_insert_callable(self):
        from editorcore.core import apply_to_selections, select_all_occurrences
        sels = select_all_occurrences(self.T, "cat")
        new, new_sels = apply_to_selections(self.T, sels, "elephant")  # 变长，偏移须正确
        self.assertEqual(new, "elephant category elephant Cat elephant\n")
        self.assertEqual([new[s:e] for s, e in new_sels], ["elephant"] * 3)
        new2, _ = apply_to_selections(self.T, sels, "")                # 删除
        self.assertEqual(new2, " category  Cat \n")
        new3, sels3 = apply_to_selections("ab cd", [(0, 0), (3, 3)], "> ")  # 零宽=插入
        self.assertEqual(new3, "> ab > cd")
        self.assertEqual(sels3, [(0, 2), (5, 7)])
        new4, _ = apply_to_selections("a b", [(0, 1), (2, 3)], lambda old, i: old.upper() + str(i))
        self.assertEqual(new4, "A0 B1")
        # 相交选区先合并再替换，不重复改同一段
        self.assertEqual(apply_to_selections("abcdef", [(0, 3), (2, 5)], "X")[0], "Xf")
        with self.assertRaises(ValueError):
            apply_to_selections("abc", [(0, 9)], "x")

    def test_partial_selection_falls_back_to_literal(self):
        from editorcore.core import select_next_occurrence
        # 只选了半个词 ca：整词口径匹配不上自己，自动退字面找下一个 ca（含 category 内）
        self.assertEqual(select_next_occurrence(self.T, [(0, 2)]), [(0, 2), (4, 6)])

    def test_cli_multi_preview_then_apply_preserves_encoding(self):
        p = self.root / "旧.txt"
        p.write_bytes("中文猫 cat category cat\n".encode("gb18030"))  # 含中文才识别为 GB18030
        self.assertEqual(cli_main(["multi", str(p), "cat"]), 0)
        self.assertEqual(cli_main(["multi", str(p), "cat", "--replace", "dog"]), 0)
        self.assertIn("cat", p.read_bytes().decode("gb18030"))  # 预览不写盘
        # --limit 1 只改第一处；--skip 跳过序号
        self.assertEqual(cli_main(["multi", str(p), "cat", "--replace", "dog",
                                   "--limit", "1", "--apply"]), 0)
        self.assertEqual(p.read_bytes().decode("gb18030"), "中文猫 dog category cat\n")
        self.assertEqual(cli_main(["multi", str(p), "cat", "--replace", "dog",
                                   "--skip", "1", "--apply"]), 0)
        self.assertEqual(p.read_bytes().decode("gb18030"), "中文猫 dog category cat\n")  # 唯一 cat 被跳过
        self.assertEqual(cli_main(["multi", str(p), "cat", "--apply"]), 2)  # 无 --replace 不许 apply
        self.assertEqual(cli_main(["multi", str(p), "cat", "--literal", "--replace", "x"]), 0)

    def test_commands_include_select_next_word(self):
        self.assertTrue(any(a == "select_next_word" for _n, a, _s in search_commands("同词")))


class TestFolding(Base):
    T = "def a():\n    if x:\n        y = 1\n    return y\ndef b():\n    pass\n"

    def test_indent_nesting_levels(self):
        from editorcore.core import fold_ranges
        r = fold_ranges(self.T)
        self.assertEqual([(x["start"], x["end"], x["level"], x["kind"]) for x in r],
                         [(1, 4, 1, "indent"), (2, 3, 2, "indent"), (5, 6, 1, "indent")])
        self.assertEqual(r[0]["preview"], "def a():")
        self.assertEqual(r.warnings, [])

    def test_blank_lines_do_not_break_fold(self):
        from editorcore.core import fold_ranges
        r = fold_ranges("def a():\n    y = 1\n\n    z = 2\ntop = 3\n")
        self.assertEqual([(x["start"], x["end"]) for x in r], [(1, 4)])

    def test_tab_indent_and_tab_width(self):
        from editorcore.core import fold_ranges
        r = fold_ranges("def a():\n\tif x:\n\t\ty = 1\n\treturn y\n")
        self.assertEqual([(x["start"], x["end"], x["level"]) for x in r],
                         [(1, 4, 1), (2, 3, 2)])
        with self.assertRaises(ValueError):
            fold_ranges("x\n", tab_width=0)

    def test_region_four_syntaxes_with_names(self):
        from editorcore.core import fold_ranges
        cases = [
            "#region 工具函数\nx = 1\n#endregion\n",
            "//#region JS区\nlet x = 1;\n//#endregion\n",
            "/*#region 样式*/\na { color: red; }\n/*#endregion*/\n",
            "<!-- #region 头部 -->\n<div>hi</div>\n<!-- #endregion -->\n",
            "// #region 带空格\nlet y = 2;\n// #endregion\n",
        ]
        for text in cases:
            r = fold_ranges(text)
            regs = [x for x in r if x["kind"] == "region"]
            self.assertEqual(len(regs), 1, text)
            self.assertEqual((regs[0]["start"], regs[0]["end"], regs[0]["level"]), (1, 3, 1))
            self.assertTrue(regs[0]["name"], text)
            self.assertEqual(r.warnings, [])

    def test_region_nested_and_name_kept_over_indent(self):
        from editorcore.core import fold_ranges
        r = fold_ranges("#region 外层\n    x = 1\n    #region 内层\n    y = 2\n"
                        "    #endregion\n#endregion\n")
        regs = [x for x in r if x["kind"] == "region"]
        self.assertEqual([(x["start"], x["end"], x["name"]) for x in regs],
                         [(1, 6, "外层"), (3, 5, "内层")])
        self.assertEqual(regs[1]["level"], 2)
        # region 起始行不重复产生缩进折叠区
        self.assertFalse(any(x["kind"] == "indent" and x["start"] == 1 for x in r))

    def test_unclosed_region_warns_no_range_and_extra_endregion(self):
        from editorcore.core import fold_ranges
        r = fold_ranges("#region 没关门\nx = 1\ny = 2\n")
        self.assertEqual([x for x in r if x["kind"] == "region"], [])
        self.assertEqual([(w["line"], w["kind"]) for w in r.warnings],
                         [(1, "unclosed_region")])
        self.assertIn("第1行", r.warnings[0]["message"])
        r2 = fold_ranges("x = 1\n#endregion\n")
        self.assertEqual([(w["line"], w["kind"]) for w in r2.warnings],
                         [(2, "unmatched_endregion")])

    def test_fold_at_innermost(self):
        from editorcore.core import fold_ranges, fold_at
        r = fold_ranges(self.T)
        self.assertEqual(fold_at(r, 3)["start"], 2)   # 最内层 if
        self.assertEqual(fold_at(r, 4)["start"], 1)   # 只在 def 内
        self.assertEqual(fold_at(r, 1)["start"], 1)   # 折叠首行本身
        self.assertIsNone(fold_at(r, 99))
        self.assertIsNone(fold_at([], 1))

    def test_fold_level(self):
        from editorcore.core import fold_ranges, fold_level
        r = fold_ranges(self.T)
        self.assertEqual([x["start"] for x in fold_level(r, 1)], [1, 5])
        self.assertEqual([x["start"] for x in fold_level(r, 2)], [2])
        self.assertEqual(fold_level(r, 9), [])
        with self.assertRaises(ValueError):
            fold_level(r, 0)

    def test_collapsed_view_hidden_counts(self):
        from editorcore.core import fold_ranges, fold_level, collapsed_view
        r = fold_ranges(self.T)
        self.assertEqual(collapsed_view(self.T, r),
                         "def a(): …（隐藏 3 行）\ndef b(): …（隐藏 1 行）\n")
        # 只折第 2 级：def a 展开、if 折叠
        self.assertEqual(collapsed_view(self.T, fold_level(r, 2)),
                         "def a():\n    if x: …（隐藏 1 行）\n    return y\n"
                         "def b():\n    pass\n")
        self.assertEqual(collapsed_view(self.T, []), self.T)  # 不折=原文

    def test_empty_and_no_folds(self):
        from editorcore.core import fold_ranges, collapsed_view
        self.assertEqual(list(fold_ranges("")), [])
        self.assertEqual(fold_ranges("").warnings, [])
        self.assertEqual(list(fold_ranges("a = 1\nb = 2\n")), [])
        self.assertEqual(collapsed_view("", []), "")

    def test_cli_folds_modes_and_encoding(self):
        import contextlib, io, json as _json
        p = self.w("a.py", "#region 工具\ndef a():\n    if x:\n        y = 1\n"
                           "    return y\n#endregion\n#region 未闭合\nz = 3\n")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(cli_main(["folds", str(p)]), 0)
        s = out.getvalue()
        self.assertIn("警告", s); self.assertIn("第7行", s)
        self.assertIn("region「工具」", s)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(cli_main(["folds", str(p), "--json", "--collapsed"]), 0)
        payload = _json.loads(out.getvalue())
        self.assertEqual(payload["warnings"][0]["line"], 7)
        self.assertIn("隐藏", payload["collapsed"])
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(cli_main(["folds", str(p), "--at", "4", "--collapsed"]), 0)
            self.assertEqual(cli_main(["folds", str(p), "--level", "2"]), 0)
        self.assertIn("折叠预览", out.getvalue())
        self.assertEqual(cli_main(["folds", str(p), "--level", "0"]), 2)
        # GB18030 中文文件走现有编码识别，不乱码
        p2 = self.root / "旧.py"
        p2.write_bytes("# 中文注释\ndef a():\n    return '你好'\n".encode("gb18030"))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(cli_main(["folds", str(p2), "--collapsed"]), 0)
        self.assertIn("def a(): …（隐藏 1 行）", out.getvalue())


class TestFoldState(Base):
    """折叠状态纯函数（2026-12-29 轮：GUI elide 渲染的状态层）。"""
    T = ("#region 区\ndef a():\n    if x:\n        y = 1\n    return y\n"
         "def b():\n    pass\n#endregion\n")  # region1-8/def2-5/if3-4/def6-7

    def ranges(self):
        from editorcore.core import fold_ranges
        return fold_ranges(self.T)

    def test_toggle_innermost_and_recursive(self):
        from editorcore.core import toggle_fold
        r = self.ranges()
        folded, target = toggle_fold(r, set(), 4)   # 光标在 y 行 → 最内层 if
        self.assertEqual((target["start"], target["end"]), (3, 4))
        self.assertEqual(folded, {(3, 4)})
        folded, _ = toggle_fold(r, folded, 3)       # 再切首行 → 展开
        self.assertEqual(folded, set())
        # Shift 递归：折 region 连内层一起折，递归展开全清
        folded, target = toggle_fold(r, set(), 1, recursive=True)
        self.assertEqual(folded, {(1, 8), (2, 5), (3, 4), (6, 7)})
        folded, _ = toggle_fold(r, folded, 1, recursive=True)
        self.assertEqual(folded, set())
        self.assertEqual(toggle_fold(r, set(), 99), (set(), None))

    def test_nested_outer_unfold_keeps_inner(self):
        from editorcore.core import toggle_fold, visible_lines
        r = self.ranges()
        folded, _ = toggle_fold(r, set(), 3)        # 折 if
        folded, _ = toggle_fold(r, folded, 2)       # 折 def a
        self.assertEqual(folded, {(3, 4), (2, 5)})
        folded, _ = toggle_fold(r, folded, 2)       # 展 def a，内层 if 保留
        self.assertEqual(folded, {(3, 4)})
        self.assertEqual(visible_lines(8, r, folded), [1, 2, 3, 5, 6, 7, 8])

    def test_fold_current_advances_outward_unfold_current(self):
        from editorcore.core import fold_current, unfold_current
        r = self.ranges()
        folded, t1 = fold_current(r, set(), 3)
        self.assertEqual((t1["start"], folded), (3, {(3, 4)}))
        folded, t2 = fold_current(r, folded, 3)     # if 已折 → 向外折 def a
        self.assertEqual(t2["start"], 2)
        folded, t3 = unfold_current(r, folded, 2)   # 展最内层已折（def a）
        self.assertEqual((t3["start"], folded), (2, {(3, 4)}))
        self.assertEqual(unfold_current(r, set(), 3), (set(), None))

    def test_fold_all_unfold_all_level_regions(self):
        from editorcore.core import (fold_all, unfold_all, fold_to_level,
                                     fold_regions_only, unfold_regions_only)
        r = self.ranges()
        self.assertEqual(fold_all(r), {(1, 8), (2, 5), (3, 4), (6, 7)})
        self.assertEqual(unfold_all(r, fold_all(r)), set())
        # 折到层级2：level>=2 折（def/if），region(level1) 展开
        self.assertEqual(fold_to_level(r, fold_all(r), 2), {(2, 5), (3, 4), (6, 7)})
        self.assertEqual(fold_to_level(r, set(), 1), fold_all(r))
        with self.assertRaises(ValueError):
            fold_to_level(r, set(), 0)
        # 只折 regions 不动已有缩进折叠；只展 regions 保留缩进折叠
        self.assertEqual(fold_regions_only(r, {(3, 4)}), {(3, 4), (1, 8)})
        self.assertEqual(unfold_regions_only(r, {(3, 4), (1, 8)}), {(3, 4)})

    def test_visible_and_hidden_lines(self):
        from editorcore.core import visible_lines, hidden_lines, fold_all
        r = self.ranges()
        self.assertEqual(hidden_lines(r, {(2, 5)}), {3, 4, 5})
        self.assertEqual(visible_lines(8, r, {(2, 5)}), [1, 2, 6, 7, 8])
        self.assertEqual(visible_lines(8, r, fold_all(r)), [1])
        self.assertEqual(visible_lines(8, r, set()), list(range(1, 9)))
        self.assertEqual(visible_lines(0, r, set()), [])

    def test_prune_stale_after_edit_and_reveal(self):
        from editorcore.core import fold_ranges, prune_folded, reveal_line
        r = self.ranges()
        # 编辑后文本变了：旧键 (2,5)/(9,9) 失效自动清除，不误藏
        r2 = fold_ranges("def a():\n    pass\n")
        self.assertEqual(prune_folded(r2, {(2, 5), (9, 9), (1, 2)}), {(1, 2)})
        self.assertEqual(prune_folded(r, None), set())
        # 跳转到被折行：展开遮住它的区，首行本身不算遮住
        new, revealed = reveal_line(r, {(1, 8), (2, 5), (3, 4)}, 4)
        self.assertEqual(new, set())
        self.assertEqual([x["start"] for x in revealed], [1, 2, 3])
        new, revealed = reveal_line(r, {(2, 5)}, 2)
        self.assertEqual((new, revealed), ({(2, 5)}, []))

    def test_folding_never_changes_saved_content(self):
        import hashlib
        from editorcore.core import fold_all, fold_to_level
        p = self.w("a.py", self.T)
        doc = open_file(p)
        before = hashlib.sha256(p.read_bytes()).hexdigest()
        r = self.ranges()
        _ = fold_all(r); _ = fold_to_level(r, set(), 2)  # 折叠只是状态集合
        save_file(doc)                                    # 文本未被折叠触碰
        self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(), before)
        self.assertEqual(p.read_text(encoding="utf-8"), self.T)

    def test_commands_include_fold_actions(self):
        actions = {a for _n, a, _s in search_commands("折叠")}
        self.assertTrue({"fold_current", "fold_all", "fold_level_2"} <= actions)
        self.assertTrue(any(a == "fold_regions" for _n, a, _s in search_commands("region")))


class TestStickyBar(Base):
    CODE = "class A:\n    def m(self):\n        x = 1\n        return x\n\ny = 2\n"

    def test_bar_items_outer_first_and_top_level_empty(self):
        from editorcore.core import sticky_bar_items
        items = sticky_bar_items(self.CODE, 4, "python")
        self.assertEqual([i["label"] for i in items], ["class A:", "def m(self):"])
        self.assertEqual([i["line"] for i in items], [1, 2])
        self.assertEqual([i["depth"] for i in items], [0, 1])
        self.assertEqual(sticky_bar_items(self.CODE, 6, "python"), [])  # 顶层→GUI 隐藏栏

    def test_bar_disabled_returns_empty(self):
        from editorcore.core import sticky_bar_items
        self.assertEqual(sticky_bar_items(self.CODE, 4, "python", enabled=False), [])

    def test_bar_max_five_keeps_innermost(self):
        from editorcore.core import sticky_bar_items
        code = "".join("    " * i + f"def f{i}():\n" for i in range(7)) + "    " * 7 + "pass\n"
        items = sticky_bar_items(code, 8, "python")
        self.assertEqual(len(items), 5)
        self.assertEqual(items[-1]["name"], "f6")   # 最内层保留
        self.assertEqual(items[0]["name"], "f2")    # 外层超出截掉

    def test_truncate_label_long_line(self):
        from editorcore.core import sticky_bar_items, truncate_label
        self.assertEqual(truncate_label("x" * 100), "x" * 59 + "…")
        self.assertEqual(truncate_label("  a   b  "), "a b")
        code = "def " + "f" * 100 + "():\n    pass\n"
        items = sticky_bar_items(code, 2, "python")
        self.assertLessEqual(len(items[0]["label"]), 60)
        self.assertTrue(items[0]["label"].endswith("…"))

    def test_sticky_setting_persists_in_session(self):
        from editorcore.core import save_session, load_session
        with tempfile.TemporaryDirectory() as td:
            cfg = Path(td) / "s.json"
            save_session(cfg, [], 0, None, settings={"sticky_scroll": False})
            self.assertEqual(load_session(cfg)["settings"], {"sticky_scroll": False})
            save_session(cfg, [], 0, None)  # 旧口径无 settings 不崩
            self.assertEqual(load_session(cfg)["settings"], {})
            self.assertEqual(load_session(Path(td) / "nope.json")["settings"], {})

    def test_commands_include_sticky_toggle(self):
        self.assertTrue(any(a == "toggle_sticky" for _n, a, _s in search_commands("粘性")))
