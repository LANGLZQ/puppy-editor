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
