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
