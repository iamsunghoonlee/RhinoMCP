# -*- coding: utf-8 -*-
#! python3
"""
NOTE:

- Reference to RhinoCommmon.dll is added by default

- You can specify your script requirements like:

    # r: <package-specifier> [, <package-specifier>]
    # requirements: <package-specifier> [, <package-specifier>]

    For example this line will ask the runtime to install
    the listed packages before running the script:

    # requirements: pytoml, keras

    You can install specific versions of a package
    using pip-like package specifiers:

    # r: pytoml==0.10.2, keras>=2.6.0

- Use env directive to add an environment path to sys.path automatically
    # env: /path/to/your/site-packages/
"""

import os, sys, json, threading, subprocess, time, glob, platform
import Rhino
import Rhino.UI as RUI
from Rhino import RhinoApp
import Eto.Forms as Forms
import Eto.Drawing as Drawing


# ---------- helpers ----------

def auto_detect_python():
    """Try to find a working external Python interpreter (CPython)."""
    # 1) PATH
    try:
        ver = subprocess.check_output(["python", "--version"], stderr=subprocess.STDOUT)
        _ = ver.decode().strip()
        which_cmd = "where" if platform.system() == "Windows" else "which"
        path = subprocess.check_output([which_cmd, "python"])
        return path.decode().splitlines()[0]
    except Exception:
        pass

    # 2) Common Windows user install
    if platform.system() == "Windows":
        user = os.environ.get("USERNAME", "")
        guesses = glob.glob(r"C:\Users\{0}\AppData\Local\Programs\Python\Python3*\python.exe".format(user))
        for g in guesses:
            if os.path.isfile(g):
                return g

    # 3) Mac/Linux fallback
    if platform.system() != "Windows":
        for candidate in ["/usr/local/bin/python3", "/opt/homebrew/bin/python3", "/usr/bin/python3"]:
            if os.path.isfile(candidate):
                return candidate
    return ""


def _pick_monospace(size=10):
    """Pick a reasonable monospace font across platforms."""
    for name in ["Consolas", "Courier New", "Menlo", "Monaco"]:
        try:
            return Drawing.Font(Drawing.FontFamily(name), size)
        except:
            pass
    try:
        return Drawing.Font(Drawing.SystemFont.Default, size)
    except:
        return None


# ---------- app settings ----------

APP_NAME = "RhinoLLMChat"
SETTINGS_DIR = os.path.join(os.path.expanduser("~"), ".rhino_mcp")
SETTINGS_PATH = os.path.join(SETTINGS_DIR, "ui_settings.json")

DEFAULT_SETTINGS = {
    "python_exe": r"",           # e.g. C:\Users\you\AppData\Local\Programs\Python\Python312\python.exe
    "planner_script": r"",       # path to rhino_llm_plan.py
    "extra_args": []             # e.g. ["--mcp-url","http://127.0.0.1:8000/sse","--model","llama3.1"]
}

def load_settings():
    try:
        if not os.path.isdir(SETTINGS_DIR):
            os.makedirs(SETTINGS_DIR)
        if os.path.isfile(SETTINGS_PATH):
            with open(SETTINGS_PATH, "r") as f:
                data = json.load(f)
                out = DEFAULT_SETTINGS.copy()
                out.update(data)
                return out
    except Exception as e:
        print("Settings load error:", e)
    return DEFAULT_SETTINGS.copy()

def save_settings(s):
    try:
        if not os.path.isdir(SETTINGS_DIR):
            os.makedirs(SETTINGS_DIR)
        with open(SETTINGS_PATH, "w") as f:
            json.dump(s, f, indent=2)
    except Exception as e:
        print("Settings save error:", e)


# ---------- settings dialog ----------

class SettingsDialog(Forms.Dialog[bool]):
    def __init__(self, settings):
        super(SettingsDialog, self).__init__()
        self.Title = "Planner Settings"
        self.Padding = Drawing.Padding(10)
        self.Resizable = False
        self.settings = settings

        # Controls (construct → set properties)
        self.tbPython = Forms.TextBox()
        self.tbPython.Text = self.settings.get("python_exe","")

        self.tbPlanner = Forms.TextBox()
        self.tbPlanner.Text = self.settings.get("planner_script","")

        self.tbExtra = Forms.TextBox()
        self.tbExtra.Text = " ".join(self.settings.get("extra_args", []))

        btnPickPy = Forms.Button()
        btnPickPy.Text = "Browse..."
        btnPickPy.Click += self.pick_python

        btnPickPlan = Forms.Button()
        btnPickPlan.Text = "Browse..."
        btnPickPlan.Click += self.pick_planner

        # Labels
        lblPy = Forms.Label();   lblPy.Text = "Python exe:"
        lblPlan = Forms.Label(); lblPlan.Text = "Planner script:"
        lblExtra = Forms.Label(); lblExtra.Text = "Extra args:"

        # Grid
        grid = Forms.DynamicLayout()
        grid.Spacing = Drawing.Size(6, 6)
        grid.AddRow(lblPy, self.tbPython, btnPickPy)
        grid.AddRow(lblPlan, self.tbPlanner, btnPickPlan)
        grid.AddRow(lblExtra, self.tbExtra)
        grid.AddRow(None)

        # Buttons row
        btnOK = Forms.Button(); btnOK.Text = "Save";   btnOK.Click += self.on_ok
        btnCancel = Forms.Button(); btnCancel.Text = "Cancel"; btnCancel.Click += self.on_cancel

        buttons = Forms.StackLayout()
        buttons.Orientation = Forms.Orientation.Horizontal
        buttons.Spacing = 8

        itmOK = Forms.StackLayoutItem(); itmOK.Control = btnOK; itmOK.Expand = False
        itmCancel = Forms.StackLayoutItem(); itmCancel.Control = btnCancel; itmCancel.Expand = False
        buttons.Items.Add(itmOK); buttons.Items.Add(itmCancel)

        # Container
        container = Forms.StackLayout()
        container.Spacing = 10
        itGrid = Forms.StackLayoutItem(); itGrid.Control = grid; itGrid.Expand = False
        itButtons = Forms.StackLayoutItem(); itButtons.Control = buttons; itButtons.Expand = False
        container.Items.Add(itGrid); container.Items.Add(itButtons)

        self.Content = container

    def pick_python(self, sender, e):
        ofd = Forms.OpenFileDialog()
        f = Forms.FileDialogFilter()
        f.Name = "Python"
        f.Extensions = [".exe", ".bin"]
        ofd.Filters.Add(f)
        if ofd.ShowDialog(self) == Forms.DialogResult.Ok:
            self.tbPython.Text = ofd.FileName

    def pick_planner(self, sender, e):
        ofd = Forms.OpenFileDialog()
        f = Forms.FileDialogFilter()
        f.Name = "Python Script"
        f.Extensions = [".py"]
        ofd.Filters.Add(f)
        if ofd.ShowDialog(self) == Forms.DialogResult.Ok:
            self.tbPlanner.Text = ofd.FileName

    def on_ok(self, sender, e):
        self.settings["python_exe"] = self.tbPython.Text.strip()
        self.settings["planner_script"] = self.tbPlanner.Text.strip()
        self.settings["extra_args"] = [a for a in self.tbExtra.Text.strip().split(" ") if a]
        save_settings(self.settings)
        self.Close(True)

    def on_cancel(self, sender, e):
        self.Close(False)


# ---------- main chat window ----------

class ChatForm(Forms.Form):
    def __init__(self):
        super(ChatForm, self).__init__()
        self.Title = "LLM Chat (MCP)"
        self.ClientSize = Drawing.Size(640, 520)
        self.Padding = Drawing.Padding(10)
        self.settings = load_settings()

        # Track lifecycle to avoid updating disposed controls
        self._is_closing = False
        self._proc = None
        self._reader_thread = None
        self.Closed += self._on_closed

        # If python_exe isn’t set, try to guess once
        if not self.settings.get("python_exe"):
            guess = auto_detect_python()
            if guess:
                self.settings["python_exe"] = guess
                save_settings(self.settings)

        # Prompt row (no PlaceholderText on TextArea in Rhino/Eto)
        self.tbPrompt = Forms.TextArea()
        self.tbPrompt.Size = Drawing.Size(600, 120)
        self.tbPrompt.Wrap = True

        # Header controls
        self.btnSend = Forms.Button()
        self.btnSend.Text = "Send"
        self.btnSend.Click += self.on_send

        self.btnSettings = Forms.Button()
        self.btnSettings.Text = "Settings..."
        self.btnSettings.Click += self.on_settings

        self.cbKeepOpen = Forms.CheckBox()
        self.cbKeepOpen.Text = "Keep window on top"
        self.cbKeepOpen.Checked = False
        self.cbKeepOpen.CheckedChanged += self.on_topmost

        # Output area
        self.outBox = Forms.TextArea()
        self.outBox.ReadOnly = True
        f = _pick_monospace(10)
        if f:
            self.outBox.Font = f
        self.outBox.Size = Drawing.Size(600, 300)
        self.outBox.Wrap = False
        self.outBox.BackgroundColor = Drawing.Color.FromArgb(245, 245, 245)

        # Header layout (horizontal)
        header = Forms.StackLayout()
        header.Orientation = Forms.Orientation.Horizontal
        header.Spacing = 8
        it_send = Forms.StackLayoutItem();     it_send.Control = self.btnSend;     it_send.Expand = False
        it_sett = Forms.StackLayoutItem();     it_sett.Control = self.btnSettings; it_sett.Expand = False
        it_keep = Forms.StackLayoutItem();     it_keep.Control = self.cbKeepOpen;  it_keep.Expand = False
        header.Items.Add(it_send); header.Items.Add(it_sett); header.Items.Add(it_keep)

        # Labels
        lblPrompt = Forms.Label();  lblPrompt.Text = "Prompt"
        lblOutput = Forms.Label();  lblOutput.Text = "Planner Output"

        # Main vertical layout
        layout = Forms.StackLayout()
        layout.Spacing = 8
        def add_item(ctrl, expand=False):
            it = Forms.StackLayoutItem()
            it.Control = ctrl
            it.Expand = expand
            layout.Items.Add(it)
        add_item(lblPrompt)
        add_item(self.tbPrompt)
        add_item(header)
        add_item(lblOutput)
        add_item(self.outBox)

        self.Content = layout

        # Modeless
        self.ShowInTaskbar = False
        self.Topmost = False

    # ---------- lifecycle ----------

    def _on_closed(self, sender, e):
        self._is_closing = True
        try:
            if self._proc and self._proc.poll() is None:
                self._proc.terminate()
        except:
            pass

    def on_topmost(self, sender, e):
        self.Topmost = bool(self.cbKeepOpen.Checked)

    # ---------- UI helpers ----------

    def append_out(self, text):
        def _append():
            if self._is_closing:
                return
            try:
                current = self.outBox.Text or ""
                self.outBox.Text = current + (text if text is not None else "") + "\n"
                # Best-effort scroll; some Eto builds don’t expose these
                try:
                    if hasattr(self.outBox, "CaretIndex"):
                        self.outBox.CaretIndex = len(self.outBox.Text)
                except:
                    pass
            except Exception as ex:
                # Last-resort: print to Rhino command line
                print("[ui-append-error]", ex)
        RhinoApp.InvokeOnUiThread(_append)

    def set_ui_enabled(self, enabled):
        def _set():
            if self._is_closing:
                return
            self.btnSend.Enabled = enabled
            self.btnSettings.Enabled = enabled
        RhinoApp.InvokeOnUiThread(_set)

    # ---------- settings ----------

    def on_settings(self, sender, e):
        dlg = SettingsDialog(self.settings)
        dlg.Owner = self
        dlg.ShowModal(self)

    # ---------- process execution ----------

    def on_send(self, sender, e):
        prompt = self.tbPrompt.Text.strip()
        if not prompt:
            self.append_out("[warn] Prompt is empty.")
            return

        py = self.settings.get("python_exe","").strip()
        plan = self.settings.get("planner_script","").strip()
        if not os.path.isfile(py):
            self.append_out("[error] Invalid Python executable. Click Settings...")
            return
        if not os.path.isfile(plan):
            self.append_out("[error] Invalid planner script path. Click Settings...")
            return

        args = [py, plan, prompt]
        extra = self.settings.get("extra_args", [])
        if extra:
            args.extend(extra)

        # pretty print the command line head
        self.set_ui_enabled(False)
        preview = " ".join(args[:3])
        self.append_out("[info] Running planner: {0} ...".format(preview))

        try:
            creationflags = 0
            if sys.platform.startswith("win"):
                creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)

            self._proc = subprocess.Popen(
                args,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL,
                bufsize=1,
                universal_newlines=True,
                encoding="utf-8",
                errors="replace",
                cwd=os.path.dirname(plan) or None,
                shell=False,
                creationflags=creationflags
            )
        except Exception as ex:
            self.append_out("[error] Failed to start planner: {0}".format(ex))
            self.set_ui_enabled(True)
            self._proc = None
            return

        self._reader_thread = threading.Thread(target=self._read_stdout, args=(self._proc,), daemon=True)
        self._reader_thread.start()

    def _read_stdout(self, proc):
        try:
            for line in iter(proc.stdout.readline, ''):
                if not line:
                    break
                if self._is_closing:
                    break
                self.append_out(line.rstrip("\r\n"))
            try:
                proc.stdout.close()
            except:
                pass
            proc.wait()
            code = proc.returncode
            if code == 0:
                self.append_out("[info] Planner finished successfully.")
            else:
                self.append_out("[error] Planner exited with code {0}.".format(code))
        except Exception as ex:
            self.append_out("[error] {0}".format(ex))
        finally:
            self.set_ui_enabled(True)
            self._proc = None
            self._reader_thread = None



# ---------- singleton window ----------

if '___RHINO_LLM_CHAT_FORM' in globals():
    try:
        if ___RHINO_LLM_CHAT_FORM:
            ___RHINO_LLM_CHAT_FORM.Close()
    except:
        pass

___RHINO_LLM_CHAT_FORM = ChatForm()
___RHINO_LLM_CHAT_FORM.Show()
