#!/usr/bin/env python3
"""小狗编辑器入口：无参数启动 GUI，带子命令走 CLI（open/search/demo）。"""
import sys
from editorcore.cli import main

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
