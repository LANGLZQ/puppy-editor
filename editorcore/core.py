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
    ("复制当前行", "duplicate_line", "Ctrl+Shift+D"), ("删除当前行", "delete_line", "Ctrl+Shift+K"),
    ("上移行", "move_line_up", "Alt+↑"), ("下移行", "move_line_down", "Alt+↓"),
    ("切换行注释", "toggle_comment", "Ctrl+/"), ("合并下一行", "join_lines", "Ctrl+J"),
    ("选中行排序", "sort_lines", ""), ("选中行去重", "dedupe_lines", ""),
    ("清理行尾空格与文末空行", "tidy_text", ""),
    ("切换书签", "toggle_bookmark", "Ctrl+F2"), ("下一个书签", "next_bookmark", "F2"),
    ("上一个书签", "prev_bookmark", "Shift+F2"),
    ("选中下一个同词（单选区版）", "select_next_word", "Ctrl+D"),
    ("折叠当前块", "fold_current", "Ctrl+Shift+["),
    ("展开当前块", "unfold_current", "Ctrl+Shift+]"),
    ("全部折叠", "fold_all", ""), ("全部展开", "unfold_all", ""),
    ("折叠到层级 1", "fold_level_1", ""), ("折叠到层级 2", "fold_level_2", ""),
    ("折叠到层级 3", "fold_level_3", ""),
    ("只折叠 #region 标记区", "fold_regions", ""),
    ("只展开 #region 标记区", "unfold_regions", ""),
    ("粘性滚动开/关（Sticky Scroll）", "toggle_sticky", ""),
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



def sticky_context(text: str, line: int, language: str = "text", max_lines: int = 5):
    """粘性上下文（学 VS Code Sticky Scroll）：光标所在嵌套作用域的标题行链，外层在前。
    基于符号（类/函数/标题）层级栈；max_lines 截断时保留最内层（VS Code 默认 5）。"""
    if max_lines < 1:
        raise ValueError("max_lines 至少为 1")
    lines = text.splitlines()
    line = max(1, min(line, max(1, len(lines))))
    stack = []
    for sym in extract_symbols(text, language):
        if sym.line >= line:
            break
        while stack and stack[-1].level >= sym.level:
            stack.pop()
        stack.append(sym)
    # 若光标已回到顶层（当前行无缩进且非空、非标题本身），作用域已结束
    cur = lines[line - 1] if lines else ""
    if language == "python" and cur.strip() and not cur[:1].isspace():
        stack = []
    return [{"line": x.line, "kind": x.kind, "name": x.name,
             "text": lines[x.line - 1].strip()} for x in stack[-max_lines:]]


def truncate_label(text: str, max_chars: int = 60) -> str:
    """粘性栏标签截断：超长行截到 max_chars 并加 …，不撑宽窗口。"""
    text = " ".join(str(text).split())
    if max_chars < 2:
        raise ValueError("max_chars 至少为 2")
    return text if len(text) <= max_chars else text[:max_chars - 1].rstrip() + "…"


def sticky_bar_items(text: str, line: int, language: str = "text",
                     enabled: bool = True, max_lines: int = 5, max_label: int = 60):
    """GUI 粘性作用域栏条目（学 VS Code Sticky Scroll，只学思路自写）：
    外层在前、最多 max_lines 层保留最内层（与 sticky_context 同口径）；
    关闭开关或顶层/无作用域时返回 []，GUI 据此隐藏栏、不占高度。"""
    if not enabled:
        return []
    return [{"line": c["line"], "kind": c["kind"], "name": c["name"],
             "label": truncate_label(c["text"], max_label), "depth": i}
            for i, c in enumerate(sticky_context(text, line, language, max_lines))]


# ---------------- 行操作 / 注释 / 书签 / 会话（Sublime/HBuilderX/VS Code/Notepad++ 思路自写） ----------------
COMMENT_PREFIX = {"python": "#", "shell": "#", "yaml": "#", "toml": "#",
                  "javascript": "//", "c": "//", "cpp": "//", "java": "//", "css": "//"}

def _split_lines(text):
    trailing = text.endswith("\n")
    lines = text.split("\n")
    if trailing:
        lines.pop()
    return lines or [""], trailing

def _join_lines(lines, trailing):
    return "\n".join(lines) + ("\n" if trailing else "")

def _clamp_range(lines, start, end):
    start = max(1, min(start, len(lines))); end = max(start, min(end, len(lines)))
    return start, end

def duplicate_lines(text, start, end=None):
    lines, tr = _split_lines(text); start, end = _clamp_range(lines, start, end or start)
    block = lines[start-1:end]; lines[end:end] = block
    return _join_lines(lines, tr), start + len(block), end + len(block)

def delete_lines(text, start, end=None):
    lines, tr = _split_lines(text); start, end = _clamp_range(lines, start, end or start)
    del lines[start-1:end]
    if not lines: lines = [""]
    return _join_lines(lines, tr), min(start, len(lines)), min(start, len(lines))

def move_lines(text, start, end, delta):
    lines, tr = _split_lines(text); start, end = _clamp_range(lines, start, end or start)
    if delta < 0 and start == 1 or delta > 0 and end == len(lines) or delta == 0:
        return text, start, end
    block = lines[start-1:end]; rest = lines[:start-1] + lines[end:]
    at = start - 1 + (1 if delta > 0 else -1)
    rest[at:at] = block
    return _join_lines(rest, tr), at + 1, at + len(block)

def toggle_comment(text, start, end, language="text"):
    prefix = COMMENT_PREFIX.get(language)
    if not prefix:
        return text, start, end
    lines, tr = _split_lines(text); start, end = _clamp_range(lines, start, end or start)
    block = [l for l in lines[start-1:end] if l.strip()]
    uncomment = bool(block) and all(l.lstrip().startswith(prefix) for l in block)
    for i in range(start-1, end):
        if not lines[i].strip():
            continue
        indent = lines[i][:len(lines[i]) - len(lines[i].lstrip())]
        body = lines[i][len(indent):]
        if uncomment:
            body = body[len(prefix):]
            if body.startswith(" "): body = body[1:]
            lines[i] = indent + body
        else:
            lines[i] = f"{indent}{prefix} {body}"
    return _join_lines(lines, tr), start, end

def join_lines(text, start, end=None):
    lines, tr = _split_lines(text); start, end = _clamp_range(lines, start, end or start)
    end = min(len(lines), max(end, start + 1)) if start < len(lines) else start
    if end == start:
        return text, start, end
    joined = " ".join(l.strip() for l in lines[start-1:end] if l.strip())
    indent = lines[start-1][:len(lines[start-1]) - len(lines[start-1].lstrip())]
    lines[start-1:end] = [indent + joined]
    return _join_lines(lines, tr), start, start

def sort_lines(text, start, end, case_sensitive=False, reverse=False):
    lines, tr = _split_lines(text); start, end = _clamp_range(lines, start, end or start)
    key = None if case_sensitive else str.lower
    lines[start-1:end] = sorted(lines[start-1:end], key=key, reverse=reverse)
    return _join_lines(lines, tr), start, end

def dedupe_lines(text, start, end):
    lines, tr = _split_lines(text); start, end = _clamp_range(lines, start, end or start)
    seen, kept = set(), []
    for l in lines[start-1:end]:
        if l not in seen:
            seen.add(l); kept.append(l)
    lines[start-1:end] = kept
    return _join_lines(lines, tr), start, start + len(kept) - 1

def tidy_text(text, trim_trailing=True, final_newline=True):
    """VS Code files.trimTrailingWhitespace/insertFinalNewline/trimFinalNewlines 思路。"""
    lines = text.split("\n")
    if trim_trailing:
        lines = [l.rstrip(" \t\r") for l in lines]
    while lines and lines[-1] == "":
        lines.pop()
    out = "\n".join(lines)
    if out and final_newline:
        out += "\n"
    return out

@dataclass
class Bookmarks:
    lines: set = field(default_factory=set)
    def toggle(self, line):
        line = int(line)
        self.lines.discard(line) if line in self.lines else self.lines.add(line)
        return line in self.lines
    def next(self, line):
        after = sorted(x for x in self.lines if x > line)
        return after[0] if after else (min(self.lines) if self.lines else None)
    def prev(self, line):
        before = sorted(x for x in self.lines if x < line)
        return before[-1] if before else (max(self.lines) if self.lines else None)
    def clear(self): self.lines.clear()

def save_session(cfg_path, tabs, active=0, folder=None, settings=None):
    """会话恢复（Notepad++ remember session / VS Code hot-exit 的克制版）：只存已保存文件路径+光标，不存未保存内容。
    settings 为可选开关字典（如 {"sticky_scroll": True}），旧会话无此键时按默认开处理。"""
    data = {"folder": folder, "active": int(active),
            "settings": dict(settings) if isinstance(settings, dict) else {},
            "tabs": [{"path": t["path"], "line": int(t.get("line", 1)), "col": int(t.get("col", 1))}
                     for t in tabs if t.get("path")]}
    p = Path(cfg_path); p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return data

def load_session(cfg_path):
    try:
        data = json.loads(Path(cfg_path).read_text(encoding="utf-8"))
        tabs = [t for t in data.get("tabs", []) if Path(t.get("path", "")).is_file()]
        return {"folder": data.get("folder") if data.get("folder") and Path(data["folder"]).is_dir() else None,
                "active": max(0, min(int(data.get("active", 0)), len(tabs) - 1)) if tabs else 0,
                "settings": data.get("settings") if isinstance(data.get("settings"), dict) else {},
                "tabs": tabs}
    except (OSError, ValueError, TypeError, AttributeError):
        return {"folder": None, "active": 0, "tabs": [], "settings": {}}

# ---------------- 多选区 / 同词多选（VS Code Ctrl+D / Sublime / Editora 思路自写） ----------------
# 口径明示：默认整词（whole_word=True，cat 不选 category 里的 cat）+ 大小写敏感
# （case_sensitive=True，与 find_all 的默认不敏感不同）；字面子串模式 whole_word=False。
# 选区为 (start, end) 字符偏移列表，顺序=添加顺序（最后一个=最近添加，供跳过/撤销）；
# normalize_selections 负责排序+去重+相交合并，apply_to_selections 内部先规范化。

def _is_word_char(ch):
    return ch == "_" or ch.isalnum()


def word_at(text: str, pos: int):
    """光标处单词 (start, end, word)；光标在词内或紧贴词尾都算，不在词上返回 None。"""
    pos = max(0, min(pos, len(text)))
    anchor = pos if pos < len(text) and _is_word_char(text[pos]) else pos - 1
    if anchor < 0 or not _is_word_char(text[anchor]):
        return None
    s = anchor
    while s > 0 and _is_word_char(text[s - 1]):
        s -= 1
    e = anchor + 1
    while e < len(text) and _is_word_char(text[e]):
        e += 1
    return s, e, text[s:e]


def find_occurrences(text: str, query: str, whole_word: bool = True,
                     case_sensitive: bool = True):
    """全部出现位置 [(start,end)]，不重叠、从左到右。空 query 返回 []。
    整词：query 首/尾为词字符时该侧前后不得再是词字符（Unicode 字母数字+下划线）；
    字面（whole_word=False）：子串匹配，cat 会命中 category 内的 cat。"""
    if not query:
        return []
    pat = re.escape(query)
    if whole_word:
        if _is_word_char(query[0]):
            pat = r"(?<!\w)" + pat
        if _is_word_char(query[-1]):
            pat = pat + r"(?!\w)"
    flags = 0 if case_sensitive else re.IGNORECASE
    return [(m.start(), m.end()) for m in re.finditer(pat, text, flags)]


def normalize_selections(selections, text_len=None):
    """排序 + 去重 + 相交合并（Editora：选区相交合并）。仅严格相交/包含/同点零宽合并；
    首尾相接的两个非空选区不合并（各自替换语义不同）。越界/倒置抛 ValueError。"""
    items = []
    for sel in selections or []:
        s, e = int(sel[0]), int(sel[1])
        if s < 0 or e < s or (text_len is not None and e > text_len):
            raise ValueError(f"非法选区 {(s, e)}（文本长 {text_len}）")
        items.append((s, e))
    out = []
    for s, e in sorted(items):
        if out:
            ps, pe = out[-1]
            if s < pe or (s == pe and (ps == pe or s == e)):
                out[-1] = (ps, max(pe, e))
                continue
        out.append((s, e))
    return out


def _mergeable(a, b):
    return len(normalize_selections([a, b])) == 1


def _dedupe_preserve(selections):
    """按添加顺序去重：与已保留选区相交/重复的丢弃（保留最近添加在末尾的顺序语义）。"""
    kept = []
    for sel in selections or []:
        s, e = int(sel[0]), int(sel[1])
        if s < 0 or e < s:
            raise ValueError(f"非法选区 {(s, e)}")
        if not any(_mergeable((s, e), k) for k in kept):
            kept.append((s, e))
    return kept


def _resolve_occurrences(text, selections, query, whole_word, case_sensitive, cursor):
    """定 query 与出现列表。query=None 时：从最近选区文本推导（零宽选区取光标处词），
    无选区取 cursor 处词。推导出的选区若不是整词出现（如只选了半个词），自动退字面口径，
    免得整词模式下连自己都匹配不上。返回 (query或None, occurrences)。"""
    if query is not None:
        return query, find_occurrences(text, query, whole_word, case_sensitive)
    anchor = None
    if selections:
        s, e = selections[-1]
        if e > s:
            anchor = (s, e)
            query = text[s:e]
        else:
            w = word_at(text, s)
            if w:
                anchor, query = (w[0], w[1]), w[2]
    if query is None:
        w = word_at(text, cursor)
        if not w:
            return None, []
        anchor, query = (w[0], w[1]), w[2]
    occ = find_occurrences(text, query, whole_word, case_sensitive)
    if whole_word and anchor not in occ:
        literal = find_occurrences(text, query, False, case_sensitive)
        if anchor in literal:
            occ = literal
    return query, occ


def select_next_occurrence(text, selections=None, query=None, whole_word=True,
                           case_sensitive=True, cursor=0):
    """逐个添加下一个同词（VS Code/Sublime Ctrl+D）：从最近选区之后找，文末回绕文首；
    已选/相交的跳过；全部已选则原样返回。无选区时先选光标处词（或 query 在 cursor 处的出现）。"""
    existing = _dedupe_preserve(selections)
    _q, occ = _resolve_occurrences(text, existing, query, whole_word, case_sensitive, cursor)
    if not occ:
        return existing
    if existing:
        after = existing[-1][1]
        ordered = [o for o in occ if o[0] >= after] + [o for o in occ if o[0] < after]
    else:
        ordered = [o for o in occ if o[1] > cursor] + [o for o in occ if o[1] <= cursor]
    for cand in ordered:
        if not any(_mergeable(cand, k) for k in existing):
            return existing + [cand]
    return existing


def skip_occurrence(text, selections, query=None, whole_word=True, case_sensitive=True):
    """跳过当前候选（VS Code Ctrl+K Ctrl+D / Sublime 同键）：把最近添加的选区换成其后
    下一个未选出现（回绕）；没有其他出现可换时原样返回，不把唯一选区跳没。"""
    existing = _dedupe_preserve(selections)
    if not existing:
        return []
    _q, occ = _resolve_occurrences(text, existing, query, whole_word, case_sensitive,
                                   existing[-1][0])
    current, rest = existing[-1], existing[:-1]
    ordered = [o for o in occ if o[0] >= current[1]] + [o for o in occ if o[0] < current[1]]
    for cand in ordered:
        if cand != current and not any(_mergeable(cand, k) for k in rest):
            return rest + [cand]
    return existing


def select_all_occurrences(text, query=None, selections=None, whole_word=True,
                           case_sensitive=True, cursor=0):
    """全选所有同词（VS Code Ctrl+Shift+L / Sublime Alt+F3），按文档顺序返回；无命中返回 []。"""
    existing = _dedupe_preserve(selections)
    _q, occ = _resolve_occurrences(text, existing, query, whole_word, case_sensitive, cursor)
    return list(occ)


def remove_last_selection(selections):
    """撤销最近添加的选区（Editora 撤销最近光标）；空列表返回 []。"""
    return _dedupe_preserve(selections)[:-1]


def apply_to_selections(text, selections, replacement):
    """在多选区同时替换/插入（零宽选区=插入点），正确处理长度变化的偏移。
    replacement 为字符串，或 callable(旧文本, 序号)->字符串（逐选区变换）。
    先规范化（排序/去重/相交合并）；返回 (新文本, 新选区)，新选区覆盖各处替换结果。"""
    sels = normalize_selections(selections, text_len=len(text))
    out, new_sels, last, offset = [], [], 0, 0
    for i, (s, e) in enumerate(sels):
        repl = replacement(text[s:e], i) if callable(replacement) else replacement
        if not isinstance(repl, str):
            raise TypeError("replacement 必须是字符串或返回字符串的 callable")
        out.append(text[last:s]); out.append(repl)
        new_sels.append((s + offset, s + offset + len(repl)))
        offset += len(repl) - (e - s)
        last = e
    out.append(text[last:])
    return "".join(out), new_sels


# ---------------- 代码折叠（学 VS Code：缩进兜底 + #region 标记） ----------------
class FoldRanges(list):
    """折叠区列表（list 子类），附带 warnings：未闭合 region / 多余 endregion 明示。
    VS Code 对未闭合 region 静默忽略；我们不产生折叠区但把行号警告带出来。"""
    def __init__(self, ranges=(), warnings=()):
        super().__init__(ranges)
        self.warnings = list(warnings)


# #region / //#region / /* #region */ / <!-- #region -->（含 #endregion）
_REGION_RE = re.compile(
    r"^\s*(?://|/\*|<!--|--|#)?\s*#(endregion|region)\b\s*(.*?)\s*(?:\*/|-->)?\s*$")


def _indent_width(line, tab_width):
    expanded = line.expandtabs(tab_width)
    return len(expanded) - len(expanded.lstrip(" "))


def fold_ranges(text: str, tab_width: int = 4):
    """代码折叠区（行号 1 起，与 sticky_context 一致），返回 FoldRanges（list+ .warnings）。

    缩进折叠（VS Code 无语法折叠时的兜底）：某非空行后跟更深缩进的非空行，
    则该行起折叠区，结束于回到同级/更浅缩进那行之前的最后一行；空行不打断
    （内部空行归入折叠区）。tab 按 tab_width 展开计宽。
    region 折叠：#region/#endregion、//#region、/*#region*/、<!-- #region -->
    等写法（带名称），折叠区含 endregion 行本身；未闭合 region 不产生折叠区
    并在 .warnings 明示行号，多余 endregion 同样警告。region 起始行与缩进
    折叠区重合时只保留 region（有名优先）。
    每项 {start, end, level, kind:'indent'|'region', name, preview}，
    level 为嵌套深度（1 起，含 region 与缩进的混合嵌套）。
    非语法感知：字符串/注释里行首的 #region 也会被识别（诚实短板）。
    """
    if tab_width < 1:
        raise ValueError("tab_width 至少为 1")
    lines = text.splitlines()
    indents = [None if not ln.strip() else _indent_width(ln, tab_width) for ln in lines]
    ranges, warnings = [], []
    # region 标记（栈配对，支持嵌套）
    stack = []  # (start_line, name)
    region_starts = set()
    for i, ln in enumerate(lines, 1):
        m = _REGION_RE.match(ln)
        if not m:
            continue
        name = re.sub(r"(?:\*/|-->)\s*$", "", m.group(2)).strip()
        if m.group(1) == "region":
            stack.append((i, name))
        elif stack:
            start, rname = stack.pop()
            region_starts.add(start)
            ranges.append({"start": start, "end": i, "kind": "region",
                           "name": rname, "preview": lines[start - 1].strip()[:120]})
        else:
            warnings.append({"line": i, "kind": "unmatched_endregion",
                             "message": f"第{i}行 #endregion 没有对应的 #region，已忽略"})
    for start, rname in stack:
        warnings.append({"line": start, "kind": "unclosed_region",
                         "message": f"第{start}行 #region"
                                    + (f"「{rname}」" if rname else "")
                                    + " 未闭合（缺 #endregion），不产生折叠区"})
    warnings.sort(key=lambda w: w["line"])
    # 缩进折叠
    n = len(lines)
    for i in range(n):
        if indents[i] is None or (i + 1) in region_starts:
            continue
        j = i + 1
        while j < n and indents[j] is None:
            j += 1
        if j >= n or indents[j] <= indents[i]:
            continue
        k = j
        while k < n and (indents[k] is None or indents[k] > indents[i]):
            k += 1
        ranges.append({"start": i + 1, "end": k, "kind": "indent", "name": "",
                       "preview": lines[i].strip()[:120]})
    ranges.sort(key=lambda r: (r["start"], -r["end"]))
    for r in ranges:
        r["level"] = 1 + sum(1 for o in ranges if o is not r
                             and o["start"] <= r["start"] <= o["end"]
                             and (o["start"] < r["start"] or o["end"] > r["end"]))
    # 字段顺序稳定：start/end/level/kind/name/preview
    ranges = [{"start": r["start"], "end": r["end"], "level": r["level"],
               "kind": r["kind"], "name": r["name"], "preview": r["preview"]}
              for r in ranges]
    return FoldRanges(ranges, warnings)


def _as_range_list(ranges):
    if isinstance(ranges, dict):  # 兼容 {"ranges": [...], "warnings": [...]}
        return list(ranges.get("ranges", []))
    return list(ranges)


def fold_at(ranges, line: int):
    """光标行所在的最内层折叠区（学 VS Code Ctrl+Shift+[ 折叠当前区）；无则 None。"""
    hits = [r for r in _as_range_list(ranges) if r["start"] <= line <= r["end"]]
    if not hits:
        return None
    return min(hits, key=lambda r: (r["end"] - r["start"], -r.get("level", 1)))


def fold_level(ranges, level: int):
    """只保留指定层级的折叠区（学 VS Code Ctrl+K Ctrl+2 折叠第 2 级）。"""
    if level < 1:
        raise ValueError("level 至少为 1")
    return [r for r in _as_range_list(ranges) if r.get("level", 1) == level]


def collapsed_view(text: str, ranges_to_fold):
    """折叠后预览文本（不改原文件）：折叠区只留首行 + … 占位并标注隐藏行数。
    嵌套/重叠折叠区只折最外层（内层已随外层隐藏）。"""
    lines = text.splitlines()
    chosen, hidden_until = [], 0
    for r in sorted(_as_range_list(ranges_to_fold), key=lambda x: (x["start"], -x["end"])):
        if r["end"] <= r["start"] or r["start"] < 1 or r["start"] > len(lines):
            continue
        if r["start"] <= hidden_until:
            continue
        chosen.append(r)
        hidden_until = r["end"]
    if not chosen:
        return text
    by_start = {r["start"]: r for r in chosen}
    out, i = [], 1
    while i <= len(lines):
        r = by_start.get(i)
        if r:
            out.append(f"{lines[i - 1]} …（隐藏 {r['end'] - r['start']} 行）")
            i = r["end"] + 1
        else:
            out.append(lines[i - 1]); i += 1
    return "\n".join(out) + ("\n" if text.endswith("\n") else "")


# ---------------- 折叠状态（纯函数，GUI elide 渲染与测试共用） ----------------
# 口径（学 VS Code，见 RESEARCH 2026-12-29 轮）：折叠只是视图状态，
# 用 (start, end) 元组集合表示已折叠区，绝不改文件文本、不进保存内容。
# 嵌套口径：外层展开时内层折叠状态保留（不重置），再次折外层/展外层后
# 内层仍按原状态显示；只有 unfold_all / 递归展开才清内层。
# 编辑口径：文本变化后按新内容重算 ranges，prune_folded 清除失效折叠
# （start/end 不再对应任何折叠区的），不崩、不误藏新文本。

def fold_key(r):
    return (r["start"], r["end"])


def prune_folded(ranges, folded):
    """只保留仍对应现有折叠区的折叠键（编辑/重载后清失效折叠）。"""
    valid = {fold_key(r) for r in _as_range_list(ranges)}
    return {tuple(k) for k in (folded or ()) if tuple(k) in valid}


def folded_ranges(ranges, folded):
    """已折叠区列表（按 start 排序），失效键自动忽略。"""
    keep = prune_folded(ranges, folded)
    return sorted((r for r in _as_range_list(ranges) if fold_key(r) in keep),
                  key=lambda r: (r["start"], -r["end"]))


def _descendants(ranges, target):
    return [r for r in _as_range_list(ranges)
            if target["start"] <= r["start"] and r["end"] <= target["end"]
            and fold_key(r) != fold_key(target)]


def toggle_fold(ranges, folded, line: int, recursive: bool = False):
    """切换光标行最内层折叠区（行号栏箭头点击语义）；返回 (新集合, 目标区|None)。
    recursive=True 为 Shift+Click 语义：折叠时连内层一起折，展开时连内层一起展。
    非递归展开外层时内层状态保留。"""
    target = fold_at(ranges, line)
    new = prune_folded(ranges, folded)
    if target is None:
        return new, None
    keys = {fold_key(target)}
    if recursive:
        keys |= {fold_key(r) for r in _descendants(ranges, target)}
    if fold_key(target) in new:
        new -= keys
    else:
        new |= keys
    return new, target


def fold_current(ranges, folded, line: int):
    """折叠光标处最内层尚未折叠的区（Ctrl+Shift+[）；已折则向外层推进。
    返回 (新集合, 目标区|None)。"""
    new = prune_folded(ranges, folded)
    hits = [r for r in _as_range_list(ranges)
            if r["start"] <= line <= r["end"] and fold_key(r) not in new]
    if not hits:
        return new, None
    target = min(hits, key=lambda r: (r["end"] - r["start"], -r.get("level", 1)))
    new.add(fold_key(target))
    return new, target


def unfold_current(ranges, folded, line: int):
    """展开光标处最内层已折叠区（Ctrl+Shift+]），内层状态保留。
    返回 (新集合, 目标区|None)。"""
    new = prune_folded(ranges, folded)
    hits = [r for r in folded_ranges(ranges, new) if r["start"] <= line <= r["end"]]
    if not hits:
        return new, None
    target = min(hits, key=lambda r: (r["end"] - r["start"], -r.get("level", 1)))
    new.discard(fold_key(target))
    return new, target


def fold_all(ranges, folded=None):
    """全部折叠（Ctrl+K Ctrl+0 语义）：所有折叠区都进集合。"""
    return {fold_key(r) for r in _as_range_list(ranges)}


def unfold_all(ranges=None, folded=None):
    """全部展开（Ctrl+K Ctrl+J 语义）。"""
    return set()


def fold_to_level(ranges, folded, level: int):
    """折叠到层级 level（Ctrl+K Ctrl+1..7 语义）：level 及更深层全部折叠，
    更浅层展开；替换当前集合，结果可预测。level=1 即只见顶层首行。"""
    if level < 1:
        raise ValueError("level 至少为 1")
    return {fold_key(r) for r in _as_range_list(ranges) if r.get("level", 1) >= level}


def fold_regions_only(ranges, folded=None):
    """只折叠 #region 标记区（Ctrl+K Ctrl+8 语义）：已有缩进折叠不动。"""
    new = prune_folded(ranges, folded)
    new |= {fold_key(r) for r in _as_range_list(ranges) if r.get("kind") == "region"}
    return new


def unfold_regions_only(ranges, folded=None):
    """只展开 #region 标记区（Ctrl+K Ctrl+9 语义）：缩进折叠保留。"""
    region_keys = {fold_key(r) for r in _as_range_list(ranges) if r.get("kind") == "region"}
    return prune_folded(ranges, folded) - region_keys


def hidden_lines(ranges, folded):
    """被折叠隐藏的行号集合（折叠首行不隐藏，start+1..end 隐藏）。"""
    out = set()
    for r in folded_ranges(ranges, folded):
        out.update(range(r["start"] + 1, r["end"] + 1))
    return out


def visible_lines(total_lines: int, ranges, folded):
    """折叠后仍可见的行号列表（1 起，含各折叠区首行）。"""
    hidden = hidden_lines(ranges, folded)
    return [i for i in range(1, max(0, total_lines) + 1) if i not in hidden]


def reveal_line(ranges, folded, line: int):
    """查找/跳转到被折叠隐藏的行时，展开所有遮住它的折叠区（首行本身不算遮住）。
    返回 (新集合, 被展开的区列表)。"""
    new = prune_folded(ranges, folded)
    revealed = [r for r in folded_ranges(ranges, new) if r["start"] < line <= r["end"]]
    for r in revealed:
        new.discard(fold_key(r))
    return new, revealed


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
