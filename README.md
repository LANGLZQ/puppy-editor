# 小狗编辑器 puppy-editor v1.1.0

轻量代码/文本编辑器：文件树、多标签、语法高亮、查找替换、文件夹搜索、命令面板。
纯 Python 标准库 + tkinter，无广告、无会员、无捆绑。

## 功能
- 文件树：打开文件夹（忽略 .git/__pycache__/node_modules 等），点击打开
- 多标签编辑：未保存 ● 标记、关闭确认（保存/不保存/取消）
- 语法高亮（自写分词 + tkinter tag）：Python / JavaScript / JSON / Markdown 的关键词、字符串、注释、数字（JSON 键、Markdown 标题/链接另分色）
- 行号、状态栏（行/列/编码 UTF-8/语言/字号/保存状态）
- 查找替换（当前文件，区分大小写可选）、文件夹内搜索（双击跳转到行）
- 命令面板：Ctrl+P 文件快速打开（模糊匹配）、Ctrl+Shift+P 命令列表（模糊搜索）
- 保存 / 另存为（覆盖已存在文件前确认）、最近文件、字号增减、深/浅主题切换
- 大文件保护：>2MB 提示只读打开或拒绝；二进制文件拒绝打开
- 彩虹括号：按嵌套深度 4 色着色（忽略字符串/注释里的括号），深浅主题一致
- 编码识别与保真：UTF-8 / UTF-8-SIG(BOM) / UTF-16 / GB18030（中文旧文件）打开，保存按原编码写回，状态栏显示真实编码
- 符号列表：Python 函数/类、JS 函数/类/箭头函数、Markdown 标题，Ctrl+Shift+O 双击跳转
- 文件夹内替换：先预览命中（不写盘），确认后才真替换，保留各文件原编码，忽略 .git 等

## 运行
```bash
python puppy_editor.py            # GUI
python puppy_editor.py open 文件.py
python puppy_editor.py search 文件夹 关键词
python puppy_editor.py symbols 文件.py            # 符号/函数列表
python puppy_editor.py replace-folder 文件夹 旧 新          # 预览不写盘
python puppy_editor.py replace-folder 文件夹 旧 新 --apply  # 确认后替换
python puppy_editor.py demo       # 自检演示
python -m unittest discover -s tests -v
python build.py                   # PyInstaller 打包（需 pip install pyinstaller）
```

## 快捷键
Ctrl+N 新建 · Ctrl+O 打开文件 · Ctrl+S 保存 · Ctrl+Shift+S 另存 · Ctrl+W 关标签
Ctrl+F 查找 · Ctrl+H 替换 · Ctrl+Shift+F 文件夹搜索 · Ctrl+P 快速打开
Ctrl+Shift+P 命令面板 · Ctrl+G 跳转行 · Ctrl+Shift+O 符号列表 · Ctrl+=/- 字号

## 诚实短板
无 LSP/智能补全/跳转定义、无插件系统、无内置终端、无调试器、无 Git 集成、
无多光标/分屏/代码折叠；高亮为基础分词（非 tree-sitter），大文件只读保护而非流式编辑；
编码支持 UTF-8/BOM/UTF-16/GB18030 保真，其余编码以替换符打开；符号列表为正则级（非 LSP），重载/嵌套 JS 可能漏检；彩虹括号不识别模板字符串插值与正则字面量。详见 RESEARCH.md。
