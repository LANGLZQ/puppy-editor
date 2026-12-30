import os, shutil, subprocess, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class TestGuiFoldSmoke(unittest.TestCase):
    def test_gui_fold_elide_smoke(self):
        """真开窗（Xvfb）跑 GUI 冒烟：嵌套文本全折/全展、elide 真隐藏、
        行号栏 ▸/▾、折叠后保存哈希不变、跳转自动展开（断言在 gui smoke 内）。

        默认跳过、设 PUPPY_EDITOR_GUI_SMOKE=1 才真开窗：GitHub Actions
        runner 上该冒烟曾让 unittest 进程在用例全过后挂起不退出
        （2026-12-23/30 两次超时取消），CI 打包不该被真开窗冒烟堵住；
        本地自用检查时显式开启照常全覆盖。"""
        if os.environ.get("PUPPY_EDITOR_GUI_SMOKE") != "1":
            self.skipTest("GUI 真开窗冒烟默认跳过，PUPPY_EDITOR_GUI_SMOKE=1 开启")
        code = "from editorcore.gui import run_gui; raise SystemExit(run_gui(smoke=True))"
        if os.environ.get("DISPLAY"):
            cmd = [sys.executable, "-c", code]
        elif shutil.which("xvfb-run"):
            cmd = ["xvfb-run", "-a", sys.executable, "-c", code]
        else:
            self.skipTest("无 DISPLAY 且无 xvfb-run，GUI 折叠冒烟跳过")
        proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=120)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("GUI fold smoke OK", proc.stdout)
        self.assertIn("GUI sticky smoke OK", proc.stdout)
        self.assertIn("GUI smoke OK", proc.stdout)


if __name__ == "__main__":
    unittest.main()
