import os, shutil, subprocess, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class TestGuiFoldSmoke(unittest.TestCase):
    def test_gui_fold_elide_smoke(self):
        """真开窗（Xvfb）跑 GUI 冒烟：嵌套文本全折/全展、elide 真隐藏、
        行号栏 ▸/▾、折叠后保存哈希不变、跳转自动展开（断言在 gui smoke 内）。"""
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
