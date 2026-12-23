# Changelog
## v1.1.0 - 2026-12-23
- 彩虹括号：核心 bracket_pairs（深度/配对位置，忽略字符串与注释）+ GUI 按深度 4 色着色，深浅主题一致。
- 编码识别与保真：UTF-8/UTF-8-SIG/UTF-16/GB18030 打开并按原编码保存（中文旧文件不再乱码/被改编码）。
- 符号列表：extract_symbols（Python/JS/Markdown）+ CLI symbols + GUI Ctrl+Shift+O 双击跳转 + 命令面板入口。
- 文件夹内替换：replace_in_folder 默认预览不写盘、--apply/确认后才写，保留原编码；CLI replace-folder + GUI 预览确认对话框。
## v1.0.0 - 2026-12-22
- 新建：文件树（忽略 .git 等）+ 多标签（未保存标记/关闭确认）+ 行号 + 状态栏
- 自写高亮分词：Python/JS/JSON/Markdown 关键词/字符串/注释/数字
- 查找替换、文件夹内搜索、Ctrl+P 快速打开、Ctrl+Shift+P 命令面板（模糊匹配）
- 保存/另存覆盖确认、最近文件、字号/深浅主题、大文件（>2MB）只读保护
- CLI：open/search/demo；GUI 分组工具栏，深浅一致；无广告/会员
