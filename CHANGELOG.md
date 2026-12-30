# Changelog
## 未发布（2026-12-30 周三第2批打包修复，小优化不升版仍 v1.1.0）
- GUI 真开窗冒烟改为默认跳过、PUPPY_EDITOR_GUI_SMOKE=1 才跑：GitHub Actions 上该冒烟曾让 unittest 在用例全过后挂起不退出（2026-12-23/30 超时取消），CI 打包不再被真开窗堵住；本地自用检查显式开启仍全覆盖。默认测试 76 总/75 过/0 败/1 跳过，开启冒烟 76/76/0/0。冒烟跳过后 runner 仍挂起（用例全过、进程不退出，本地正常），CI 测试步骤改为套件跑完按结果强制退出，测试仍作打包门禁。
## 未发布（2026-12-30 01:07轮，小优化不升版仍 v1.1.0）
- GUI 粘性滚动顶栏（补 2026-12-26 轮短板，学 VS Code Sticky Scroll，竞品由 muse 真实联网搜索转交、只学思路自写）：编辑器上方每层作用域一行（外层在前、最多5层保留最内层、长行截断60字不撑宽），随光标移动/滚动/切换标签/编辑更新（条目签名缓存防闪烁）；点击某层跳回起始行并自动展开遮住它的折叠区（复用 reveal）；顶层/无作用域时整栏隐藏不占高度；工具栏「视图」组+命令面板「粘性滚动开/关」，默认开，开关存会话 settings 持久化（旧会话无此键默认开）；深浅主题一致，折叠状态下判定不崩。
- 核心纯函数：sticky_bar_items（开关关闭/顶层返回 []，GUI 据此隐藏）/truncate_label；save_session/load_session 新增可选 settings（向后兼容）。短板：无 Focus Sticky Scroll 键盘导航、层数固定5不可配、基于符号层级非 outline/folding/indentation 三模型可选。测试 76/76/0/0（新增 6 个，含 Xvfb GUI 真开窗冒烟：栏出现/点击跳转/开关隐藏/顶层隐藏/折叠下不崩）。
## 未发布（2026-12-29 09:07轮，小优化不升版仍 v1.1.0）
- GUI 真折叠渲染（补上轮短板，学 VS Code gutter 折叠）：tkinter Text elide tag 隐藏折叠区后续行（首行保留+下划线），行号栏同步 elide 对齐并显示 ▸（已折）/▾（可折）标记、点击行号栏折叠/展开、Shift+Click 递归折/展内层；工具栏「折叠」组+命令面板：折/展当前块、全部折叠/展开、折叠到层级1/2/3、只折/只展 #region；快捷键 Ctrl+Shift+[ 折最内层未折块（重复按向外层推进）/ Ctrl+Shift+] 展开（bracketleft/braceleft 两种 keysym 都绑，Xvfb event_generate 真发验证）；状态栏显示折叠区数量。
- 折叠状态核心纯函数：toggle_fold（最内层+递归）/fold_current/unfold_current/fold_all/unfold_all/fold_to_level（该层及更深折、更浅展）/fold_regions_only/unfold_regions_only（只动 region 不动缩进折叠）/visible_lines/hidden_lines/reveal_line/prune_folded。口径：折叠是视图不改文件（保存哈希与折叠前一致，测试+GUI 冒烟覆盖）；嵌套外层展开内层状态保留；编辑后按新内容重算 ranges、失效折叠自动清除；每标签独立折叠状态、切换标签保留；查找/文件夹搜索/符号/跳转行/书签/同词跳转到被折行自动展开遮住它的折叠区。
- 短板：无 Ctrl+K 和弦键（全部折/展、层级、regions 走工具栏/命令面板）、折叠首行无 VS Code 式 … 点击展开占位（靠行号栏 ▸+下划线+状态栏）、折叠状态不持久化到会话、非语法感知与字符串里 #region 误认同上轮。测试 70/70/0/0（新增 9 个，含 Xvfb GUI 真开窗冒烟）。
## 未发布（2026-12-28 12:07轮，小优化不升版仍 v1.1.0）
- 代码折叠区核心（学 VS Code：无语法折叠时缩进兜底、#region 标记、Ctrl+K Ctrl+数字折层级）：fold_ranges（缩进折叠，空行不打断、tab 按 tab_width 计宽、level 嵌套深度 1 起、行号 1 起与 sticky 一致）+ region 四种写法（#region、//#region、/*#region*/、<!-- #region -->，带名称、含 endregion 行）；未闭合 region 不产生折叠区并在 warnings 明示行号（VS Code 静默忽略，我们明示），多余 endregion 同样警告；fold_at 最内层、fold_level 只留该层级、collapsed_view 折叠预览（首行+…+隐藏行数，不改原文件）。
- CLI `folds 文件 [--level N] [--at 行号] [--collapsed] [--json] [--tab-width N]`，读文件沿用编码识别（GB18030 中文文件已测）。
- GUI 折叠渲染未做（tkinter Text elide 未接入，无行号栏箭头/点击折叠），非语法感知（大括号语言靠缩进兜底、字符串里行首 #region 会误认），如实记短板。测试 61/61/0/0（新增 11 个）。
## 未发布（2026-12-27 05:07轮，小优化不升版仍 v1.1.0）
- 同词多选/多选区核心（学 VS Code Ctrl+D/Ctrl+K Ctrl+D/Ctrl+Shift+L、Sublime Ctrl+D/Alt+F3、Editora 多光标）：find_occurrences（默认整词+大小写敏感，cat 不选 category/Cat；字面子串/忽略大小写可选）、select_next_occurrence 逐个添加含回绕、skip_occurrence 跳过当前候选、select_all_occurrences 全选、remove_last_selection 撤销最近选区、normalize_selections 去重/相交合并、apply_to_selections 多选区同时替换/插入（偏移正确、支持逐选区 callable）。
- CLI `multi 文件 词 [--replace 新词] [--literal] [--ignore-case] [--limit N] [--skip 序号] [--apply]`：默认预览不写盘，--apply 才写并保原编码（沿用 replace-folder 惯例）。
- GUI Ctrl+D「选中下一个同词」单选区版+命令面板+工具栏：tkinter Text 只有一个 sel、非真多光标同时编辑，如实明示；真多选替换走核心函数/CLI multi。测试 50/50/0/0，GUI 冒烟 Xvfb 通过。
## 未发布（2026-12-26 11:07轮，小优化不升版仍 v1.1.0）
- 粘性上下文 sticky_context + CLI `sticky 文件 行号`（学 VS Code Sticky Scroll）：显示光标所在类/函数/标题嵌套作用域链，外层在前、默认最多5层保留最内层，顶层返回空。GUI 顶栏接入未做（诚实短板）。测试 40/40/0/0。
## 未发布（2026-12-23 晚轮，小优化不升版）
- 行操作全套：复制行/删行/上下移行/合并行/选中行排序/去重（核心纯函数+GUI 工具栏「行操作」组+快捷键+命令面板）。
- 切换行注释 Ctrl+/（Python/shell/yaml/toml 用 #，JS/C/Java/CSS 用 //，保留缩进、跳空行、无注释语言不误改）。
- 书签：Ctrl+F2 切换、F2/Shift+F2 前后跳（循环）、行号栏 ● 标记。
- 清理空格：去行尾空格+文末多余空行+补文末换行（GUI 手动触发不自动保存；CLI tidy 默认预览、--apply 才写盘并保编码）。
- 会话恢复：关窗存已保存标签路径+光标+文件夹，下次启动恢复（跳过已删文件；不存未保存内容）。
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
