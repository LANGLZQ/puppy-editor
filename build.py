#!/usr/bin/env python3
import subprocess, sys
cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--onefile", "--windowed",
       "--name", "puppy-editor", "--collect-all", "editorcore", "puppy_editor.py"]
print("Running:", " ".join(cmd)); raise SystemExit(subprocess.call(cmd))
