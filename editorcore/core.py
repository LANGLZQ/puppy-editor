"""小狗编辑器核心：文件树/文档/高亮分词/查找替换/文件夹搜索/模糊匹配/最近文件。

纯标准库。自写实现，只学同类优点，不复制任何编辑器代码。
"""
from __future__ import annotations
import json, os, re
from dataclasses import dataclass, field
from pathlib import Path

VERSION = "1.1.0"
MAX_FILE_BYTES = 2 * 1024 * 1024  # >2MB 大文件保护
IGNORED_DIRS = {".git", ".svn", ".hg", "__pycache__", "node_modules", ".venv", "venv",
                ".idea", ".vscode", "dist", "build", ".tox", ".mypy_cache", ".pytest_cache"}
IGNORED_SUFFIXES = {".pyc", ".pyo", ".exe", ".dll", ".so", ".dylib", ".png", ".jpg",
                    ".jpeg", ".gif", ".ico", ".zip", ".gz", ".pdf", ".mp3", ".mp4", ".bin"}

LANG_BY_SUFFIX = {".py": "python", ".pyw": "python", ".js": "javascript", ".mjs": "javascript",
                  ".ts": "javascript", ".json": "json", ".md": "markdown", ".markdown": "markdown",
                  ".txt": "text", ".html": "html", ".css": "css", ".toml": "toml", ".yml": "yaml",
                  ".yaml": "yaml", ".sh": "shell", ".c": "c", ".cpp": "cpp", ".java": "java"}

KEYWORDS = {
    "python": set("False None True and as assert async await break class continue def del elif else except finally for from global if import in is lambda nonlocal not or pass raise return try while with yield print len range str int list dict set".split()),
    "javascript": set("break case catch class const continue debugger default delete do else export extends false finally for function if import in instanceof let new null return super switch this throw true try typeof undefined var void while yield async await of static get set console".split()),
    "json": {"true", "false", "null"},
    "markdown": set(),
    "text": set(),
}

COMMANDS = [
    ("新建文件", "new_file", "Ctrl+N"), ("打开文件", "open_file", "Ctrl+O"),
    ("打开文件夹", "open_folder", "Ctrl+K Ctrl+O"), ("保存", "save", "Ctrl+S"),
    ("另存为", "save_as", "Ctrl+Shift+S"), ("关闭标签", "close_tab", "Ctrl+W"),
    ("查找", "find", "Ctrl+F"), ("查找替换", "replace", "Ctrl+H"),
    ("文件夹内搜索", "search_folder", "Ctrl+Shift+F"),
    ("快速打开文件", "quick_open", "Ctrl+P"), ("命令面板", "command_palette", "Ctrl+Shift+P"),
    ("切换深色/浅色主题", "toggle_theme", ""), ("增大字号", "font_bigger", "Ctrl+="),
    ("减小字号", "font_smaller", "Ctrl+-"), ("最近文件", "recent_files", ""),
    ("跳转到行", "goto_line", "Ctrl+G"), ("全选", "select_all", "Ctrl+A"),
    ("符号列表", "symbols", "Ctrl+Shift+O"), ("文件夹内替换", "replace_folder", ""),
]


class LargeFileError(Exception):
    def __init__(self, path, size):
        super().__init__(f"文件过大（{size} 字节 > {MAX_FILE_BYTES}）：{path}")
        self.path, self.size = str(path), size


class BinaryFileError(Exception):
    pass


class OverwriteRefused(Exception):
    pass


def detect_language(path) -> str:
    return LANG_BY_SUFFIX.get(Path(path).suffix.lower(), "text")


@dataclass
class Document:
    path: str | None = None
    text: str = ""
    dirty: bool = False
    readonly: bool = False
    encoding: str = "UTF-8"
    language: str = "text"

    @property
    def title(self) -> str:
        name = Path(self.path).name if self.path else "未命名"
        return ("● " if self.dirty else "") + name + ("（只读）" if self.readonly else "")

    def set_text(self, text: str):
        if self.readonly:
            raise PermissionError("只读文档不能编辑")
        if text != self.text:
            self.text, self.dirty = text, True


def is_ignored(path: Path) -> bool:
    return any(part in IGNORED_DIRS for part in path.parts) or path.suffix.lower() in IGNORED_SUFFIXES


def list_tree(root, max_entries=5000):
    """返回 [(相对路径, 是否目录, 深度)]，目录在前、按名排序，忽略 .git 等。"""
    root = Path(root)
    if not root.is_dir():
        raise NotADirectoryError(str(root))
    out = []

    def walk(d: Path, depth: int):
        if len(out) >= max_entries:
            return
        try:
            entries = sorted(d.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
        except OSError:
            return
        for e in entries:
            if e.name in IGNORED_DIRS or e.suffix.lower() in IGNORED_SUFFIXES:
                continue
            out.append((str(e.relative_to(root)), e.is_dir(), depth))
            if e.is_dir():
                walk(e, depth + 1)
            if len(out) >= max_entries:
                return
    walk(root, 0)
    return out


def collect_files(root, max_files=5000):
    root = Path(root)
    return [str(Path(root) / rel) for rel, is_dir, _ in list_tree(root, max_files * 2)
            if not is_dir][:max_files]


def open_file(path, allow_large=False, readonly_large=False) -> Document:
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(str(p))
    size = p.stat().st_size
    if size > MAX_FILE_BYTES and not (allow_large or readonly_large):
        raise LargeFileError(p, size)
    raw = p.read_bytes()
    if b"\x00" in raw[:8192] and not raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        raise BinaryFileError(f"疑似二进制文件，拒绝打开：{p}")
    text, encoding = decode_bytes(raw)
    return Document(path=str(p), text=text, readonly=bool(readonly_large and size > MAX_FILE_BYTES),
                    encoding=encoding, language=detect_language(p))


def decode_bytes(raw: bytes):
    """识别 BOM/UTF-8/GB18030（中文旧文件），返回 (文本, 编码名)；保存时按原编码写回。"""
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw.decode("utf-8-sig"), "UTF-8-SIG"
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16"), "UTF-16"
    try:
        return raw.decode("utf-8"), "UTF-8"
    except UnicodeDecodeError:
        pass
    try:
        return raw.decode("gb18030"), "GB18030"
    except UnicodeDecodeError:
        return raw.decode("utf-8", errors="replace"), "UTF-8"


def save_file(doc: Document, path=None, confirm_overwrite=False) -> str:
    """保存/另存。另存到已存在且不是当前文件时，未确认则拒绝覆盖。"""
    target = Path(path or doc.path or "")
    if not str(target):
        raise ValueError("没有保存路径")
    if doc.readonly:
        raise PermissionError("只读文档不能保存")
    if path and target.exists() and (not doc.path or Path(doc.path).resolve() != target.resolve()) \
            and not confirm_overwrite:
        raise OverwriteRefused(f"目标已存在，未确认覆盖：{target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    codec = {"UTF-8": "utf-8", "UTF-8-SIG": "utf-8-sig", "UTF-16": "utf-16",
             "GB18030": "gb18030"}.get((doc.encoding or "UTF-8").upper(), "utf-8")
    try:
        data = doc.text.encode(codec)
    except (UnicodeEncodeError, LookupError):
        data = doc.text.encode("utf-8"); doc.encoding = "UTF-8"
    target.write_bytes(data)
    doc.path, doc.dirty, doc.language = str(target), False, detect_language(target)
    return str(target)


# ---------------- 语法高亮分词（自写） ----------------
@dataclass
class Token:
    kind: str  # keyword|string|comment|number|heading|key|link
    start: int
    end: int
    text: str


_PATTERNS = {
    "python": [
        ("comment", r"#[^\n]*"),
        ("string", r"(?:[rbfRBF]{0,2})('''(?:.|\n)*?'''|\"\"\"(?:.|\n)*?\"\"\"|'(?:\\.|[^'\\\n])*'|\"(?:\\.|[^\"\\\n])*\")"),
        ("number", r"\b\d+(?:\.\d+)?(?:[eE][+-]?\d+)?\b"),
        ("word", r"[A-Za-z_]\w*"),
    ],
    "javascript": [
        ("comment", r"//[^\n]*|/\*(?:.|\n)*?\*/"),
        ("string", r"'(?:\\.|[^'\\\n])*'|\"(?:\\.|[^\"\\\n])*\"|`(?:\\.|[^`\\])*`"),
        ("number", r"\b\d+(?:\.\d+)?(?:[eE][+-]?\d+)?\b"),
        ("word", r"[A-Za-z_$][\w$]*"),
    ],
    "json": [
        ("key", r"\"(?:\\.|[^\"\\])*\"(?=\s*:)"),
        ("string", r"\"(?:\\.|[^\"\\])*\""),
        ("number", r"-?\b\d+(?:\.\d+)?(?:[eE][+-]?\d+)?\b"),
        ("word", r"[A-Za-z]+"),
    ],
    "markdown": [
        ("heading", r"^#{1,6}\s[^\n]*"),
        ("comment", r"<!--(?:.|\n)*?-->"),
        ("string", r"`[^`\n]+`"),
        ("link", r"\[[^\]\n]*\]\([^)\n]*\)"),
        ("number", r"\b\d+(?:\.\d+)?\b"),
    ],
}
_PATTERNS["text"] = [("number", r"\b\d+(?:\.\d+)?\b")]
for _lang in ("html", "css", "toml", "yaml", "shell", "c", "cpp", "java"):
    _PATTERNS.setdefault(_lang, _PATTERNS["javascript"])


def tokenize(text: str, language: str = "text"):
    """按优先级扫描，返回不重叠 Token 列表（word 仅保留关键词）。"""
    pats = _PATTERNS.get(language, _PATTERNS["text"])
    keywords = KEYWORDS.get(language, set())
    compiled = [(kind, re.compile(p, re.MULTILINE)) for kind, p in pats]
    tokens, i, n = [], 0, len(text)
    while i < n:
        best = None
        for kind, rx in compiled:
            m = rx.match(text, i)
            if m and m.end() > i:
                best = (kind, m)
                break  # 优先级即列表顺序
        if best:
            kind, m = best
            if kind == "word":
                if m.group() in keywords:
                    tokens.append(Token("keyword", m.start(), m.end(), m.group()))
            else:
                tokens.append(Token(kind, m.start(), m.end(), m.group()))
            i = m.end()
        else:
            i += 1
    return tokens


def offset_to_line_col(text: str, offset: int):
    offset = max(0, min(offset, len(text)))
    line = text.count("\n", 0, offset) + 1
    col = offset - (text.rfind("\n", 0, offset))  # 1-based
    return line, col


# ---------------- 查找 / 替换 / 文件夹搜索 ----------------
def find_all(text: str, query: str, case_sensitive=False, regex=False):
    if not query:
        return []
    flags = 0 if case_sensitive else re.IGNORECASE
    pat = query if regex else re.escape(query)
    try:
        return [(m.start(), m.end()) for m in re.finditer(pat, text, flags)]
    except re.error as e:
        raise ValueError(f"正则错误：{e}") from e


def replace_all(text: str, query: str, replacement: str, case_sensitive=False, regex=False):
    hits = find_all(text, query, case_sensitive, regex)
    if not hits:
        return text, 0
    if regex:
        flags = 0 if case_sensitive else re.IGNORECASE
        new, n = re.subn(query, replacement, text, flags=flags)
        return new, n
    out, last = [], 0
    for s, e in hits:
        out.append(text[last:s]); out.append(replacement); last = e
    out.append(text[last:])
    return "".join(out), len(hits)


@dataclass
class SearchHit:
    path: str
    line: int
    col: int
    preview: str


def search_in_folder(root, query, case_sensitive=False, regex=False, max_hits=500):
    hits = []
    for fp in collect_files(root):
        p = Path(fp)
        try:
            if p.stat().st_size > MAX_FILE_BYTES:
                continue
            text = p.read_text(encoding="utf-8", errors="strict")
        except (OSError, UnicodeDecodeError):
            continue
        for s, _e in find_all(text, query, case_sensitive, regex):
            line, col = offset_to_line_col(text, s)
            preview = text.splitlines()[line - 1].strip()[:160] if text.splitlines() else ""
            hits.append(SearchHit(fp, line, col, preview))
            if len(hits) >= max_hits:
                return hits
    return hits


# ---------------- 模糊匹配（命令面板 / Ctrl+P） ----------------
def fuzzy_score(query: str, candidate: str):
    """子序列模糊匹配打分：连续/词首/开头加分，越短越好。None=不匹配。"""
    if not query:
        return 0
    q, c = query.lower(), candidate.lower()
    score, qi, prev = 0, 0, -2
    for i, ch in enumerate(c):
        if qi < len(q) and ch == q[qi]:
            score += 10
            if i == prev + 1:
                score += 15  # 连续
            if i == 0 or c[i - 1] in "/\\_- .":
                score += 12  # 词首
            prev, qi = i, qi + 1
    if qi < len(q):
        return None
    if q in c:
        score += 30
    return score - len(candidate) // 8


def fuzzy_filter(query: str, candidates, limit=50):
    scored = [(fuzzy_score(query, c), c) for c in candidates]
    scored = [(s, c) for s, c in scored if s is not None]
    scored.sort(key=lambda x: (-x[0], x[1].lower()))
    return [c for _s, c in scored[:limit]]


def search_commands(query: str):
    names = [c[0] for c in COMMANDS]
    by_name = {c[0]: c for c in COMMANDS}
    return [by_name[n] for n in fuzzy_filter(query, names)]


# ---------------- 彩虹括号 / 符号列表 / 文件夹替换 ----------------
_BRACKET_PAIRS = {"(": ")", "[": "]", "{": "}"}
_BRACKET_CLOSE = {v: k for k, v in _BRACKET_PAIRS.items()}


def bracket_pairs(text: str, language: str = "text"):
    """彩虹括号：返回 [(位置, 字符, 深度, 配对位置或None)]，忽略字符串/注释里的括号。"""
    masked = [(t.start, t.end) for t in tokenize(text, language)
              if t.kind in ("string", "comment")]

    def in_mask(i):
        return any(a <= i < b for a, b in masked)
    out, stack = [], []  # stack: (char, pos, index_in_out)
    for i, ch in enumerate(text):
        if ch not in _BRACKET_PAIRS and ch not in _BRACKET_CLOSE:
            continue
        if in_mask(i):
            continue
        if ch in _BRACKET_PAIRS:
            depth = len(stack)
            stack.append((ch, i, len(out)))
            out.append([i, ch, depth, None])
        elif stack and stack[-1][0] == _BRACKET_CLOSE[ch]:
            _open, open_pos, open_idx = stack.pop()
            out.append([i, ch, len(stack), open_pos])
            out[open_idx][3] = i
        else:
            out.append([i, ch, 0, None])  # 未配对的右括号
    return [tuple(x) for x in out]


def matching_bracket(text: str, pos: int, language: str = "text"):
    for p, _ch, _d, match in bracket_pairs(text, language):
        if p == pos:
            return match
    return None


@dataclass
class Symbol:
    name: str
    kind: str  # function|class|heading
    line: int
    col: int = 1
    level: int = 0


def extract_symbols(text: str, language: str = "text"):
    """符号/函数列表（Notepad++ Function List / Sublime Goto @ 思路，自写正则）。"""
    out = []
    for lineno, line in enumerate(text.splitlines(), 1):
        if language == "markdown":
            m = re.match(r"(#{1,6})\s+(.+?)\s*#*$", line)
            if m:
                out.append(Symbol(m.group(2).strip(), "heading", lineno, 1, len(m.group(1))))
        elif language == "python":
            m = re.match(r"(\s*)(?:async\s+)?def\s+([A-Za-z_]\w*)", line)
            kind = "function"
            if not m:
                m = re.match(r"(\s*)class\s+([A-Za-z_]\w*)", line); kind = "class"
            if m:
                out.append(Symbol(m.group(2), kind, lineno, len(m.group(1)) + 1,
                                  len(m.group(1)) // 4))
        elif language == "javascript":
            m = (re.match(r"(\s*)(?:export\s+)?(?:async\s+)?function\s+([A-Za-z_$][\w$]*)", line)
                 or re.match(r"(\s*)(?:export\s+)?class\s+([A-Za-z_$][\w$]*)", line)
                 or re.match(r"(\s*)(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?\(", line))
            if m:
                kind = "class" if "class" in line.split(m.group(2))[0] else "function"
                out.append(Symbol(m.group(2), kind, lineno, len(m.group(1)) + 1,
                                  len(m.group(1)) // 2))
    return out


def replace_in_folder(root, query, replacement, case_sensitive=False, regex=False,
                      apply=False, max_files=5000):
    """文件夹内替换：默认只预览（dry-run）不写盘；apply=True 才真写，并保留各文件原编码。
    返回 {"files":[{"path","count"}], "total":n, "applied":bool}。"""
    if not query:
        raise ValueError("查找内容不能为空")
    find_all("", query, case_sensitive, regex)  # 先校验正则合法
    files, total = [], 0
    for fp in collect_files(root, max_files):
        p = Path(fp)
        try:
            if p.stat().st_size > MAX_FILE_BYTES:
                continue
            raw = p.read_bytes()
        except OSError:
            continue
        if b"\x00" in raw[:8192] and not raw.startswith((b"\xff\xfe", b"\xfe\xff")):
            continue
        text, encoding = decode_bytes(raw)
        new, n = replace_all(text, query, replacement, case_sensitive, regex)
        if not n:
            continue
        files.append({"path": fp, "count": n}); total += n
        if apply:
            doc = Document(path=fp, text=new, encoding=encoding)
            save_file(doc)
    return {"files": files, "total": total, "applied": bool(apply)}


# ---------------- 最近文件 / 设置 ----------------
@dataclass
class RecentFiles:
    items: list = field(default_factory=list)
    limit: int = 15

    def add(self, path):
        p = str(Path(path))
        self.items = [p] + [x for x in self.items if x != p]
        self.items = self.items[: self.limit]
        return self.items

    def existing(self):
        return [p for p in self.items if Path(p).is_file()]

    def save(self, cfg_path):
        Path(cfg_path).parent.mkdir(parents=True, exist_ok=True)
        Path(cfg_path).write_text(json.dumps(self.items, ensure_ascii=False), encoding="utf-8")

    @classmethod
    def load(cls, cfg_path):
        try:
            data = json.loads(Path(cfg_path).read_text(encoding="utf-8"))
            return cls(items=[str(x) for x in data][:15])
        except (OSError, ValueError):
            return cls()


def default_config_path():
    base = Path(os.environ.get("APPDATA") or Path.home() / ".config")
    return base / "puppy-editor" / "recent.json"


def clamp_font_size(n) -> int:
    return max(8, min(32, int(n)))


THEMES = {
    "light": {"bg": "#ffffff", "fg": "#1f2328", "gutter_bg": "#f6f8fa", "gutter_fg": "#8b949e",
              "keyword": "#cf222e", "string": "#0a3069", "comment": "#6a737d", "number": "#0550ae",
              "heading": "#0550ae", "key": "#116329", "link": "#0969da", "select": "#b6e3ff",
              "bracket0": "#b58900", "bracket1": "#6f42c1", "bracket2": "#005cc5", "bracket3": "#22863a"},
    "dark": {"bg": "#0d1117", "fg": "#e6edf3", "gutter_bg": "#161b22", "gutter_fg": "#6e7681",
             "keyword": "#ff7b72", "string": "#a5d6ff", "comment": "#8b949e", "number": "#79c0ff",
             "heading": "#79c0ff", "key": "#7ee787", "link": "#58a6ff", "select": "#264f78",
             "bracket0": "#ffd700", "bracket1": "#da70d6", "bracket2": "#179fff", "bracket3": "#7ee787"},
}
