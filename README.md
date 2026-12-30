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
- 行操作：复制行 Ctrl+Shift+D、删行 Ctrl+Shift+K、Alt+↑↓ 移行、Ctrl+J 合并行、选中行排序/去重（命令面板）
- 切换行注释 Ctrl+/、书签 Ctrl+F2/F2/Shift+F2（行号栏 ●）、清理行尾空格与文末空行（手动触发）
- 会话恢复：关窗记住已保存标签+光标+文件夹，下次自动恢复（不存未保存内容）
- 文件夹内替换：先预览命中（不写盘），确认后才真替换，保留各文件原编码，忽略 .git 等
- 同词多选：核心多选区模型（逐个添加含回绕/跳过候选/全选/撤销最近/相交合并/多选同时替换），默认整词+大小写敏感（cat 不选 category/Cat），字面子串与忽略大小写可选；CLI multi 预览不写盘、--apply 保编码写盘；GUI Ctrl+D 为单选区版（移到下一个同词，非真多光标）
- 代码折叠区（核心+CLI）：缩进折叠兜底（空行不打断、tab 计宽、嵌套层级）+ #region 标记折叠（#region、//#region、/*#region*/、<!-- #region --> 四种写法带名称）；未闭合 region 不产生折叠区并明示行号警告（多余 endregion 同样警告）；按层级折叠（学 Ctrl+K Ctrl+2）、光标行最内层折叠区、折叠预览（首行+…+隐藏行数，不改原文件）
- 粘性滚动顶栏（学 VS Code Sticky Scroll）：编辑器上方每层作用域一行钉住（外层在前、最多5层保留最内层、长行截断），随光标/滚动/切标签/编辑更新；点击某层跳回其起始行（被折叠遮住自动展开）；顶层/无作用域时整栏隐藏不占高度；工具栏「视图」组/命令面板「粘性滚动开/关」开关，默认开，状态存会话 settings 持久化；核心 sticky_context+CLI sticky 同口径
- GUI 真折叠：elide tag 隐藏折叠区后续行（首行保留+下划线），行号栏 ▸/▾ 标记同步对齐、点击行号栏折/展、Shift+Click 递归；工具栏「折叠」组/命令面板可全部折叠/展开、折叠到层级1/2/3、只折/只展 #region；Ctrl+Shift+[ 折当前块（重复按向外层）/ Ctrl+Shift+] 展开；状态栏显示折叠区数。折叠只是视图不改文件（保存内容逐字不变），嵌套外层展开内层状态保留，编辑后失效折叠自动清除，查找/跳转到被折行自动展开

## 运行
```bash
python puppy_editor.py            # GUI
python puppy_editor.py open 文件.py
python puppy_editor.py search 文件夹 关键词
python puppy_editor.py symbols 文件.py            # 符号/函数列表
python puppy_editor.py replace-folder 文件夹 旧 新          # 预览不写盘
python puppy_editor.py replace-folder 文件夹 旧 新 --apply  # 确认后替换
python puppy_editor.py tidy 文件.py          # 预览清理（--apply 写盘）
python puppy_editor.py multi 文件.py cat                       # 列同词全部出现（整词/大小写敏感）
python puppy_editor.py multi 文件.py cat --replace dog         # 多选替换预览（不写盘）
python puppy_editor.py multi 文件.py cat --replace dog --skip 2 --apply  # 跳过第2处后写盘保编码
python puppy_editor.py folds 文件.py                  # 列折叠区（缩进+region，未闭合明示警告）
python puppy_editor.py folds 文件.py --level 2 --collapsed  # 只折第2级并预览（不改原文件）
python puppy_editor.py folds 文件.py --at 42          # 第42行所在最内层折叠区
python puppy_editor.py folds 文件.py --json           # JSON（含 warnings）
python puppy_editor.py sticky 文件.py 42              # 第42行所在作用域链（粘性上下文）
python puppy_editor.py demo       # 自检演示
python -m unittest discover -s tests -v
python build.py                   # PyInstaller 打包（需 pip install pyinstaller）
```

## 快捷键
Ctrl+N 新建 · Ctrl+O 打开文件 · Ctrl+S 保存 · Ctrl+Shift+S 另存 · Ctrl+W 关标签
Ctrl+F 查找 · Ctrl+H 替换 · Ctrl+Shift+F 文件夹搜索 · Ctrl+P 快速打开
Ctrl+Shift+P 命令面板 · Ctrl+G 跳转行 · Ctrl+Shift+O 符号列表 · Ctrl+=/- 字号
Ctrl+Shift+D 复制行 · Ctrl+Shift+K 删行 · Alt+↑↓ 移行 · Ctrl+/ 注释 · Ctrl+J 合并行 · Ctrl+F2/F2 书签 · Ctrl+D 下一个同词（单选区版） · Ctrl+Shift+[ 折叠当前块 · Ctrl+Shift+] 展开当前块（全部折/展、层级、regions 在工具栏「折叠」组/命令面板）

## 诚实短板
无 LSP/智能补全/跳转定义、无插件系统、无内置终端、无调试器、无 Git 集成、
GUI 无真多光标同时编辑（tkinter 单 sel，Ctrl+D 仅单选区移位；多选替换在核心/CLI multi）、无分屏/AI；代码折叠为缩进兜底+region 标记（非语法感知），GUI 折叠无 Ctrl+K 和弦键（全部折/展、层级、regions 走工具栏/命令面板）、折叠首行无 … 点击展开占位（行号栏 ▸+下划线代替）、折叠状态不持久化到会话，且非语法感知（大括号语言靠缩进兜底非括号配对，字符串/注释里行首 #region 会误认）；整词口径汉字属 \w，紧贴汉字的英文词需 --literal；会话恢复只存已保存文件（未保存内容不恢复）；高亮为基础分词（非 tree-sitter），大文件只读保护而非流式编辑；
编码支持 UTF-8/BOM/UTF-16/GB18030 保真，其余编码以替换符打开；符号列表为正则级（非 LSP），重载/嵌套 JS 可能漏检；彩虹括号不识别模板字符串插值与正则字面量；粘性栏基于符号层级（非 VS Code 的 outline/folding/indentation 三模型可选）、无 Focus Sticky Scroll 键盘导航、层数固定5不可配。详见 RESEARCH.md。
