# RESEARCH — 同类调研（只学优点，自写实现，守许可证）

方法：网络搜索 + GitHub 仓库信息核对。未复制任何同类代码/素材；VS Code 核心
（Code-OSS，github.com/microsoft/vscode）与 Lite XL（github.com/lite-xl/lite-xl）
为 MIT、Zed 为 GPL、Notepad++ 为 GPL、Sublime Text 为闭源付费——本项目全部自写，
不引入其代码，故无许可证传染问题。

## 1. VS Code（重点）
- 搜谁：VS Code 功能全攻略（布局/命令面板/Ctrl+P/全局搜索）、GitHub microsoft/vscode（MIT，Code-OSS 与发行版区别）。
- 抽什么：活动栏+侧边文件树+多标签编辑区+底部状态栏的布局；Ctrl+P 模糊快速打开；
  Ctrl+Shift+P 命令面板；Ctrl+Shift+F 全局搜索；未保存圆点标记；深浅主题。
- 落地：文件树+多标签（● 未保存）+状态栏（行列/编码）；Ctrl+P/Ctrl+Shift+P 双面板
  模糊匹配；文件夹内搜索双击跳转；深/浅主题与字号切换。
- 没做：LSP 补全/跳转定义、插件市场、内置终端、调试器、Git、远程开发、AI 辅助、分屏。

## 2. Sublime Text
- 搜谁：Sublime 快捷键/Goto Anything/命令面板/多重选区资料（闭源付费）。
- 抽什么：Goto Anything 的子序列模糊匹配（输 MAT 找 MyAwesomeThinger）；命令面板
  一切功能可搜；极速轻量。
- 落地：自写 fuzzy_score（子序列+连续/词首/子串加分）用于 Ctrl+P 与命令面板；
  纯标准库保持轻量、秒开。
- 没做：多光标/多重选区、minimap、宏、符号跳转（@）、列选择。

## 3. Notepad++
- 搜谁：Notepad++ 功能资料（语法高亮/Find in Files/编码菜单/大文件，GPL）。
- 抽什么：按扩展名自动高亮、文件夹内查找替换、编码显示、大文件跳过高亮的保护思路、多标签。
- 落地：扩展名→语言映射自动高亮；文件夹搜索；状态栏显示 UTF-8；>2MB 大文件
  提示只读/拒绝（比其 200MB 跳高亮更保守，适配 tkinter 性能）。
- 没做：90+ 语言高亮、编码转换（GBK 等）、正则替换 UI、代码折叠、插件、会话恢复。

## 4. Zed
- 搜谁：Zed 功能资料（Rust/GPU 渲染、tree-sitter、命令面板、协作，GPL）。
- 抽什么：速度优先、命令面板为中心、项目面板+快速打开的快捷键体系与 VS Code 一致降低学习成本。
- 落地：沿用 Ctrl+P / Ctrl+Shift+P / Ctrl+Shift+F 快捷键习惯；高亮分词增量式
  防抖（编辑后 300ms 再高亮）避免卡顿。
- 没做：GPU 渲染、tree-sitter 精确高亮、LSP、实时协作、AI、Vim 模式、多缓冲区编辑。

## 5. Lite XL
- 搜谁：Lite XL 资料与 GitHub lite-xl/lite-xl、lite-xl-plugins（MIT，Lua+SDL2，<5MB）。
- 抽什么：小而快、核心可读可改、深浅配色主题、插件按需加载不臃肿。
- 落地：纯标准库零依赖、单文件可读核心（editorcore/core.py）、深/浅两套配色
  键名一致、功能克制不堆砌。
- 没做：Lua 插件系统、自定义主题文件、自动补全、括号自动闭合插件等。

## 结论
取 VS Code 的布局与双面板、Sublime 的模糊匹配、Notepad++ 的文件夹搜索与大文件
保护、Zed 的快捷键习惯、Lite XL 的轻量克制；全部用标准库+tkinter 自写。
无广告、无会员、无捆绑弹窗。

## 2026-12-23 中午轮复搜（逐家列名）
- Zed（zed-industries/zed，GPL）：2025-12 上线 rainbow brackets（彩虹括号，按嵌套层级着色，50 行分块避免全局状态），后续修 markdown 混色/大文件性能；2026-04 达 1.0（Git/SSH/调试）。学到→落地：彩虹括号按深度着色、忽略字符串/注释。没做：tree-sitter/LSP/GPU/协作。
- VS Code（microsoft/vscode，MIT）：bracket pair colorization 为标配，命令面板/快速打开生态。学到：括号配对着色与命令面板一致性（本工具已有后者，本轮补前者）。没做：插件/LSP/终端/调试。
- Notepad++（GPL）：8.8.6（2025-10-07）查找替换多行粘贴、全只读命令行模式、Function List 增 CSS/改进 SQL 与 C#；长期强项为编码菜单、Find in Files 替换。学到→落地：符号/函数列表、文件夹内替换（先预览后确认）、编码识别保真。没做：90+ 语言、插件、宏、会话快照。
- Sublime Text（闭源付费）：Goto Anything 含 @ 符号跳转、Ctrl+D 多重选区。学到：符号跳转入口（Ctrl+Shift+O+双击）。没做：多光标/minimap/列选择。
- Lite XL（lite-xl/lite-xl，MIT）：2.1.8（2025-06）SDL3、畸形模式警告、C++ 数字分隔符高亮。学到：轻量克制不变；高亮细节可继续补。没做：Lua 插件。

## 2026-12-23 晚轮复搜（逐家列名）
- 榜单/评测：TopKG 2026 编辑器天梯（Cursor/VS Code/Neovim/Zed）、aidev.fit 2026 对比（VS Code/Cursor/JetBrains/Zed/Neovim）、runmytool 2026 编辑器格局、XDA 轻量编辑器（Zed/Helix/Lapce）、Open Source Drop/GitHub 星标（Helix 47.4k、Lapce 39.3k、Lite XL）。学到：AI/LSP/GPU 是大厂护城河，轻量编辑器靠开箱即用与键盘流；本工具不硬拼 AI/LSP，补高频键盘行操作。
- VS Code（microsoft/vscode，MIT）/Session Saver 插件/文件设置速查：files.trimTrailingWhitespace、insertFinalNewline、trimFinalNewlines、hotExit 恢复未保存、会话保存标签+光标。学到→落地：tidy_text 清理（手动触发不偷改）、会话恢复只存已保存文件路径+光标+文件夹（克制版，不存未保存内容防隐私/误恢复）。
- Notepad++（GPL）/Caxton 对照/备份说明：Remember current session、session snapshot 周期备份、Trim Trailing Space、Tabs↔Spaces。学到→落地：会话恢复+行尾清理；没做周期备份未保存内容、列模式、宏。
- Sublime Text（闭源付费）快捷键表：Ctrl+Shift+D 复制行、Ctrl+Shift+K 删行、Ctrl+Shift+↑↓ 移行、Ctrl+J 合并行、Ctrl+/ 注释、F9 排序、Ctrl+F2/F2 书签。学到→落地：全套行操作+书签（Alt+↑↓ 移行与 VS Code 一致，其余沿用 Sublime）。
- HBuilderX（国产，DCloud 文档/极客技巧）：moveLinesUp/Down、duplicate、deleteLines、joinLines、commentLine、删行尾空格、恢复关闭标签。学到：行操作应进命令面板可搜→本轮全部登记 COMMANDS。没做智能双击/扩大选区/多光标。
- Helix（helix-editor/helix，MPL-2.0）/Lapce（lapce/lapce，Apache-2.0）/Lite XL（MIT）/Zed（GPL）/Neovim/Cursor/JetBrains：开箱 LSP/tree-sitter/多选区/GPU/AI。只学「零配置可用」思路；没做 LSP/tree-sitter/多光标/AI/插件（诚实短板）。

## 2026-12-26 11:07轮
- VS Code Sticky Scroll：作用域标题钉在编辑器顶部、maxLineCount 默认5；Sublime Text：minimap/Goto Anything/多光标。抽：作用域链核心函数+CLI 先行，GUI 顶栏待接。

## 2026-12-27 05:07轮（同词多选，muse 真实联网搜索）
- VS Code Basic editing（code.visualstudio.com）：Ctrl+D 选光标处词、再按加下一个同词，Ctrl+K Ctrl+D 跳过不想改的，Ctrl+Shift+L 全选所有同词，Esc 回单光标。抽：逐个添加/跳过/全选三件套的语义与快捷键习惯。
- Sublime Text（refmint.com 速查）：Ctrl+D 逐个加、Alt+F3 全选、Ctrl+K Ctrl+D 跳过。抽：与 VS Code 一致的键位共识，印证三件套为标配。
- Editora Docs（editora-project.dev）：多光标、跳过、撤销最近光标、选区相交合并。抽：remove_last_selection 撤销最近选区、normalize_selections 相交合并/去重。
- 落地：核心纯函数多选区模型（默认整词+大小写敏感，字面/忽略大小写可选）+ CLI multi（预览默认不写盘、--apply 保编码）+ GUI Ctrl+D 单选区版。没做/差距：tkinter Text 单 sel 无法真多光标同时打字，GUI 只能把唯一选区移到下一个同词；多选同时替换靠核心/CLI。汉字属 Unicode \w，紧贴汉字的英文词不算整词（需 --literal）。

## 2026-12-28 12:07轮（代码折叠，VS Code 折叠专题）
- codemia.io（VS Code 代码折叠指南）：折叠层级 Ctrl+K Ctrl+1..7 按层级折叠、Ctrl+K Ctrl+0 全部折叠/Ctrl+K Ctrl+J 全部展开、Ctrl+Shift+[ / ] 折叠/展开当前区；editor.foldingStrategy 可切 auto（语言语法折叠）/indentation（纯缩进折叠）。抽：fold_level 只保留该层级、fold_at 光标行最内层区的语义；无语法提供方时缩进兜底是 VS Code 官方兜底策略，适合本工具非 LSP 现状。
- rune.codes（VS Code region 折叠）：#region/#endregion 按语言注释语法写（Python #region、JS //#region、CSS /* #region */、HTML <!-- #region -->），可带名称分组大文件；未闭合 region VS Code 静默不折叠、无任何提示。抽：四种写法+名称全支持；未闭合我们比 VS Code 多一步——不产生折叠区但 warnings 明示行号，多余 endregion 同样警告，免得用户对着不折的 region 猜。
- w3reference.com（VS Code 折叠参考）：缩进折叠行为——更深缩进起折叠区、回到同级/更浅处结束、空行不打断折叠区、折叠后首行尾显示 … 占位；行号栏箭头点击折叠/展开。抽：空行不打断、collapsed_view 首行+…+隐藏行数（比 VS Code 多标行数）；行号栏箭头 GUI 渲染未做（tkinter elide 未接入，诚实短板）。
- 落地：核心 fold_ranges/fold_at/fold_level/collapsed_view 纯函数 + CLI folds（--level/--at/--collapsed/--json，编码识别沿用现有 open_file）。没做/差距：GUI 折叠渲染与状态持久化、语法感知折叠（括号配对/tree-sitter）、折叠区内搜索跳转联动；字符串里行首 #region 会误认。

## 2026-12-29 09:07轮（GUI 折叠渲染，muse 本轮真实联网搜索，本助手未自行搜索）
- VS Code 折叠（rune.codes、codemia.io、w3reference.com、albin-thomas.web.app 引 VS Code Docs）：gutter chevron 点击折叠/展开、Shift+Click 递归折叠内层、折叠后首行显示 ... 点击展开、Ctrl+Shift+[ 折最内层 / Ctrl+Shift+] 展开、Ctrl+K Ctrl+0 全部折叠、Ctrl+K Ctrl+J 全部展开、Ctrl+K Ctrl+1..7 折到层级、Ctrl+K Ctrl+8/9 只折/展 marker regions、折叠是视图不改文件不进 diff。抽：gutter 点击+Shift 递归、Ctrl+Shift+[/]、全部/层级/regions 语义、视图不改文件口径全落地；没做 Ctrl+K 和弦键（工具栏/命令面板代替）与首行 ... 点击占位（行号栏 ▸+下划线代替）。
- tkinter 实现路径（code-examples.net、TkDocs profjahier.github.io）：Text tag 的 elide=True 隐藏文本实现 folding editor，tag 范围控制显隐。抽：elide tag 隐藏折叠区 start.end..end.end（首行保留、末行换行保留），行号栏同法 elide 对齐；保存 get 仍取全文本故哈希不变（已测）。
- 落地：核心折叠状态纯函数（toggle/fold_current/unfold_current/fold_all/unfold_all/fold_to_level/fold_regions_only/unfold_regions_only/visible_lines/reveal_line/prune_folded）+ GUI elide 渲染/行号栏标记点击/工具栏命令面板/状态栏计数/跳转自动展开。口径自定并写清：嵌套外层展开内层保留、编辑后失效折叠自动清除、每标签独立状态不持久化。

## 2026-12-30 01:07轮（GUI 粘性滚动顶栏，竞品由 muse 真实联网搜索转交，本助手未自行搜索）
- VS Code Sticky Scroll（albin-thomas.web.app、rune.codes、howtogeek.com、itechguides.com、cosmiclearn.com 转述官方文档）：滚动时把当前嵌套作用域起始行钉在编辑器顶部、点击钉住行跳回作用域开头、editor.stickyScroll.enabled 默认开（1.87起）、maxLineCount 默认5（1-20）、defaultModel 三种 outline/folding/indentation、Focus Sticky Scroll 键盘上下+Enter 跳转、View 菜单/命令面板 Toggle。抽：顶栏钉住+点击跳回+默认开+最多5层+命令面板开关全落地（工具栏「视图」组代替 View 菜单，开关持久化到会话 settings）。
- 落地：核心 sticky_bar_items/truncate_label 纯函数（复用 2026-12-26 轮 sticky_context）+ GUI 每标签顶栏（每层一行、外层在前、长行截断、顶层隐藏不占高、点击 reveal 跳转）。没做/差距：Focus Sticky Scroll 键盘导航、maxLineCount 可配（固定5）、defaultModel 三模型可选（基于符号层级一种）、滚动位置驱动（本实现以光标行为准，滚动时同步刷新但链不变）。只学思路自写，未复制代码。
