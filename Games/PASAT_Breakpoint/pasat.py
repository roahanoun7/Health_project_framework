"""
PASAT (Paced Serial Addition Test) for the Breakpoint study.

Run:  python pasat.py        (Python 3.9+, nothing to install)

How it works: a digit (1-9) appears every few seconds. The participant adds it to
the digit BEFORE it and types the sum. No Enter needed: whatever is in the field
when the next digit appears is recorded as the answer. When run in the study
framework, PASAT summary metrics are included in the whole-game results.

Timing: response_time_ms = first keystroke after the digit appeared,
        last_key_ms      = last keystroke (answer complete).
"""
import platform
import random
import subprocess
import time
import tkinter as tk
from datetime import datetime
from pathlib import Path

# ======================= SETTINGS: change these =======================
INTERVAL_SECONDS = 3.0        # time between digits (3.0 is the classic slow version)
N_DIGITS = 21                 # 21 digits = 20 answers
PRACTICE_DIGITS = 8           # length of the practice round
SHOW_DIGIT_ON_SCREEN = True   # False = audio only (needs the audio folder below)
CONDITIONS = ["no_break", "walking", "doomscrolling"]
TIMEPOINTS = ["pre_break", "post_break", "final"]
SESSIONS = ["1", "2", "3"]

BASE = Path(__file__).parent
AUDIO_DIR = BASE / "audio"    # spoken digits 1.wav ... 9.wav (create them with make_audio.py)
USE_AUDIO = False              # False = no voice, even if the audio files exist

# Colours and font
BG, CARD, CARD2 = "#0f172a", "#1e293b", "#334155"
TEXT, MUTED = "#e2e8f0", "#94a3b8"
ACCENT, GOOD, BAD = "#38bdf8", "#34d399", "#f87171"
FONT = "Helvetica"
COLOR_KEYS = {
    BG: "background",
    CARD: "surface",
    CARD2: "surface_alt",
    TEXT: "foreground",
    MUTED: "muted",
    ACCENT: "accent",
    GOOD: "good",
    BAD: "bad",
}
# ======================================================================


# ---------------------------- helpers ----------------------------
def make_sequence(n):
    """Random digits 1-9, never the same digit twice in a row."""
    digits = [random.randint(1, 9)]
    while len(digits) < n:
        d = random.randint(1, 9)
        if d != digits[-1]:
            digits.append(d)
    return digits


def audio_ready():
    """True when the voice is switched on and all nine digit files exist."""
    return USE_AUDIO and all((AUDIO_DIR / f"{d}.wav").exists() for d in range(1, 10))


def voice_status():
    """Text for the start screen, so you can see at once if the voice is ready."""
    if not USE_AUDIO:
        return "Voice: off (USE_AUDIO is False)", BAD
    if audio_ready():
        return "Voice: on (9 audio files found)", GOOD
    return "Voice: off. No audio files found. Run make_audio.py first.", BAD


def play_audio(digit):
    """Play audio/<digit>.wav if the voice is on. Does nothing otherwise."""
    path = AUDIO_DIR / f"{digit}.wav"
    if not audio_ready():
        return
    try:
        system = platform.system()
        if system == "Windows":
            import winsound
            winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC)
        elif system == "Darwin":
            subprocess.Popen(["afplay", str(path)])
        else:
            subprocess.Popen(["aplay", "-q", str(path)])
    except Exception as error:   # the test keeps running; the problem shows in the terminal
        print("Audio problem:", error)


def label(parent, text, size=14, color=TEXT, bold=False, **kw):
    widget = tk.Label(parent, text=text, bg=parent["bg"], fg=color,
                      font=(FONT, size, "bold" if bold else "normal"), **kw)
    widget._pasat_foreground_key = COLOR_KEYS.get(color, "foreground")
    return widget


def button(parent, text, command, primary=True):
    """A flat button (a Label, so it looks the same on Windows, Mac and Linux)."""
    colors = getattr(parent, "_pasat_theme_colors", None) or {}
    bg, fg = (
        (colors.get("button", ACCENT), colors.get("button_foreground", "#06202e"))
        if primary
        else (colors.get("surface_alt", CARD2), colors.get("foreground", TEXT))
    )
    b = tk.Label(parent, text=text, bg=bg, fg=fg, font=(FONT, 13, "bold"),
                 padx=30, pady=12, cursor="hand2")
    b._pasat_button_primary = primary
    b.bind("<Button-1>", lambda e: command())
    b.bind("<Enter>", _button_enter)
    b.bind("<Leave>", _button_leave)
    return b


def _button_enter(event):
    widget = event.widget
    colors = getattr(widget, "_pasat_theme_colors", {})
    widget.config(
        bg=colors.get("hover", "#7dd3fc")
        if widget._pasat_button_primary
        else colors.get("border", "#475569")
    )


def _button_leave(event):
    widget = event.widget
    colors = getattr(widget, "_pasat_theme_colors", {})
    widget.config(
        bg=colors.get("button", ACCENT)
        if widget._pasat_button_primary
        else colors.get("surface_alt", CARD2)
    )


# ---------------------------- the app ----------------------------
class PasatPage(tk.Frame):
    def __init__(self, parent, controller=None):
        super().__init__(parent, bg=BG)
        self.controller = controller
        self.theme_colors = {
            "background": BG,
            "foreground": TEXT,
            "surface": CARD,
            "surface_alt": CARD2,
            "button": ACCENT,
            "button_foreground": "#06202e",
            "hover": "#7dd3fc",
            "hover_foreground": "#06202e",
            "border": CARD2,
            "input": CARD,
            "input_foreground": TEXT,
            "muted": MUTED,
            "accent": ACCENT,
            "good": GOOD,
            "bad": BAD,
        }
        self._pasat_background_key = "background"
        self.configure(bg=BG)
        self.job = None            # pending timer, so we can cancel it
        self.info = {}             # participant ID, session, condition, timepoint
        self.main = tk.Frame(self, bg=BG)
        self.main._pasat_background_key = "background"
        self.main._pasat_theme_colors = self.theme_colors
        self.main.pack(fill="both", expand=True, padx=40, pady=30)
        if self.controller is None:
            self.bind("<Escape>", lambda e: self.show_setup())  # Esc = stop, nothing saved
            self.show_setup()

    def apply_theme(self, colors=None):
        """Apply the framework palette to PASAT's existing widgets."""
        if colors is not None:
            self.theme_colors.update(colors)
        self.theme_colors.setdefault("good", GOOD)
        self.theme_colors.setdefault("bad", BAD)
        self._apply_widget_theme(self, self.theme_colors["background"])

    def _apply_widget_theme(self, widget, parent_background):
        colors = self.theme_colors
        background = colors.get(
            getattr(widget, "_pasat_background_key", None),
            parent_background,
        )
        widget._pasat_theme_colors = colors

        if isinstance(widget, tk.Frame):
            widget.configure(bg=background)
        elif isinstance(widget, tk.Label):
            if getattr(widget, "_pasat_button_primary", None) is not None:
                primary = widget._pasat_button_primary
                background = colors["button"] if primary else colors["surface_alt"]
                foreground = (
                    colors["button_foreground"] if primary else colors["foreground"]
                )
                widget.configure(bg=background, fg=foreground)
            else:
                foreground = colors.get(
                    getattr(widget, "_pasat_foreground_key", "foreground"),
                    colors["foreground"],
                )
                widget.configure(bg=background, fg=foreground)
        elif isinstance(widget, tk.Entry):
            background = colors["input"]
            widget.configure(
                bg=background,
                fg=colors["input_foreground"],
                insertbackground=colors["input_foreground"],
                selectbackground=colors["hover"],
                highlightbackground=colors["border"],
                highlightcolor=colors["accent"],
            )
        elif isinstance(widget, tk.Checkbutton):
            widget.configure(
                bg=background,
                fg=colors["foreground"],
                selectcolor=colors["surface_alt"],
                activebackground=background,
                activeforeground=colors["foreground"],
            )
        elif isinstance(widget, tk.OptionMenu):
            background = colors["surface_alt"]
            widget.configure(
                bg=background,
                fg=colors["foreground"],
                activebackground=colors["hover"],
                activeforeground=colors["hover_foreground"],
            )
            widget.nametowidget(widget.cget("menu")).configure(
                bg=background,
                fg=colors["foreground"],
                activebackground=colors["hover"],
                activeforeground=colors["hover_foreground"],
            )
        elif isinstance(widget, tk.Canvas):
            background = colors["surface_alt"]
            widget.configure(bg=background)

        for child in widget.winfo_children():
            self._apply_widget_theme(child, background)

    def clear(self):
        if self.job:
            self.after_cancel(self.job)
            self.job = None
        for w in self.main.winfo_children():
            w.destroy()

    # ---- screen 1: setup ----
    def show_setup(self):
        self.clear()
        label(self.main, "PASAT", 44, ACCENT, True).pack(pady=(10, 0))
        label(self.main, "Paced Serial Addition Test  ·  Breakpoint study", 13, MUTED).pack(pady=(0, 24))

        card = tk.Frame(self.main, bg=CARD, padx=36, pady=28)
        card._pasat_background_key = "surface"
        card.pack()
        self.v_pid = tk.StringVar(value=self.info.get("participant_id", ""))
        self.v_ses = tk.StringVar(value=self.info.get("session", SESSIONS[0]))
        self.v_con = tk.StringVar(value=self.info.get("condition", CONDITIONS[0]))
        self.v_tp = tk.StringVar(value=self.info.get("timepoint", TIMEPOINTS[0]))
        self.v_prac = tk.BooleanVar(value=True)

        label(card, "Participant ID", 11, MUTED).grid(row=0, column=0, sticky="w")
        entry = tk.Entry(card, textvariable=self.v_pid, font=(FONT, 16), width=22, bg=BG, fg=TEXT,
                         insertbackground=TEXT, relief="flat", highlightthickness=2,
                         highlightbackground=CARD2, highlightcolor=ACCENT)
        entry.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(2, 16), ipady=6)
        entry.focus()
        entry.bind("<Return>", lambda e: self.check_setup())

        for col, (name, var, options) in enumerate([("Session", self.v_ses, SESSIONS),
                                                    ("Condition", self.v_con, CONDITIONS),
                                                    ("Timepoint", self.v_tp, TIMEPOINTS)]):
            label(card, name, 11, MUTED).grid(row=2, column=col, sticky="w", padx=(0, 12))
            if name == "Condition":
                menu = tk.OptionMenu(
                    card, var, *options, command=self.update_timepoint_options
                )
            else:
                menu = tk.OptionMenu(card, var, *options)
            menu.config(font=(FONT, 12), bg=CARD2, fg=TEXT, relief="flat", highlightthickness=0, width=12)
            menu.grid(row=3, column=col, sticky="ew", padx=(0, 12), pady=(2, 16))
            if name == "Timepoint":
                self.timepoint_menu = menu
        self.update_timepoint_options()

        tk.Checkbutton(card, text="Do a short practice round first", variable=self.v_prac, bg=CARD, fg=TEXT,
                       selectcolor=BG, activebackground=CARD, activeforeground=TEXT,
                       font=(FONT, 12)).grid(row=4, column=0, columnspan=3, sticky="w", pady=(0, 18))
        button(card, "Continue", self.check_setup).grid(row=5, column=0, columnspan=3)
        text, color = voice_status()
        label(self.main, text, 12, color).pack(pady=14)
        self.apply_theme()

    def update_timepoint_options(self, *_):
        """Only offer timepoints that are valid for the selected condition."""
        if self.v_con.get() == "no_break":
            options = ("final",)
        else:
            options = ("pre_break", "post_break")

        menu = self.timepoint_menu["menu"]
        menu.delete(0, "end")
        for option in options:
            menu.add_radiobutton(
                label=option,
                variable=self.v_tp,
                value=option,
            )
        if self.v_tp.get() not in options:
            self.v_tp.set(options[0])

    def check_setup(self):
        pid = self.v_pid.get().strip()
        if not pid or not pid.replace("-", "").replace("_", "").isalnum():
            label(self.main, "Enter an ID using letters, numbers, - or _ (no names).", 12, BAD).pack(pady=10)
            self.apply_theme()
            return
        self.info = {"participant_id": pid, "session": self.v_ses.get(),
                     "condition": self.v_con.get(), "timepoint": self.v_tp.get()}
        #self.practice_first = self.v_prac.get()
        self.show_instructions()

    def start_session(self, participant_id, session, condition, timepoint):
        """Start the framework's PASAT stage with metadata supplied by its session."""
        self.info = {
            "participant_id": participant_id,
            "session": str(session),
            "condition": condition,
            "timepoint": timepoint,
        }
        self.practice_first = False
        self.show_instructions()

    # ---- screen 2: instructions ----
    def show_instructions(self):
        self.clear()
        label(self.main, "How it works", 32, ACCENT, True).pack(pady=(10, 16))
        text = ("A digit appears every few seconds.\n\n"
                "Add it to the digit BEFORE it, and type the sum. No need to press Enter.\n"
                "Answer before the next digit appears.\n\n"
                "Example:  3  →  5  →  2\n"
                "Answer 8 (3 + 5) when the 5 appears, then 7 (5 + 2) when the 2 appears.\n\n"
                "Do not add running totals. If you miss one, just carry on.\n"
                "The first digit needs no answer.")
        box = tk.Frame(self.main, bg=CARD, padx=40, pady=30)
        box._pasat_background_key = "surface"
        box.pack()
        label(box, text, 15, TEXT, justify="left").pack()
        row = tk.Frame(self.main, bg=BG)
        row.pack(pady=26)
        button(row, "Back", self.show_setup, primary=False).pack(side="left", padx=8)
        button(row, "Start", lambda: self.start_run(self.practice_first)).pack(side="left", padx=8)
        self.apply_theme()

    # ---- screen 3: the test ----
    def start_run(self, practice):
        self.clear()
        self.practice = practice
        self.game_started_at = None
        self.digits = make_sequence(PRACTICE_DIGITS if practice else N_DIGITS)
        self.trials, self.i = [], -1
        self.answer = self.rt = None
        self.onset = self.t_first = self.t_last = None

        label(self.main, "PRACTICE" if practice else "TEST", 14, MUTED, True).pack()
        self.digit_lbl = label(self.main, "", 150, ACCENT, True)
        self.digit_lbl.pack(pady=(20, 10), expand=True)
        # Only digits, max 2 characters (the biggest sum is 9 + 8 = 17)
        only_digits = self.register(lambda s: s == "" or (s.isdigit() and len(s) <= 2))
        self.entry = tk.Entry(self.main, font=(FONT, 34), width=5, justify="center", bg=CARD, fg=TEXT,
                              insertbackground=TEXT, relief="flat", highlightthickness=2,
                              highlightbackground=CARD2, highlightcolor=ACCENT,
                              validate="key", validatecommand=(only_digits, "%P"))
        self.entry.pack(ipady=8)
        self.entry.bind("<Key>", self.on_key)        # no Enter: we just note the timing
        self.entry.focus_force()
        self.status = label(self.main, "", 13, MUTED)
        self.status.pack(pady=12)
        self.bar = tk.Canvas(self.main, height=8, bg=CARD2, highlightthickness=0)
        self.bar.pack(fill="x", pady=(10, 0))
        self.apply_theme()
        self.countdown(3)

    def countdown(self, n):
        if n == 0:
            self.t_start = time.perf_counter()
            if not self.practice and self.controller is not None:
                self.game_started_at = datetime.now().astimezone()
            self.tick()
            return
        self.digit_lbl._pasat_foreground_key = "muted"
        self.digit_lbl.config(text=str(n), fg=self.theme_colors["muted"])
        self.status.config(text="Get ready…")
        self.job = self.after(1000, self.countdown, n - 1)

    def tick(self):
        """Runs once per digit: score the previous pair, then show the next digit."""
        self.score_previous_pair()
        self.i += 1
        if self.i >= len(self.digits):
            self.finish()
            return
        digit = self.digits[self.i]
        self.onset = time.perf_counter()
        self.t_first = self.t_last = None
        self.entry.delete(0, "end")
        self.digit_lbl._pasat_foreground_key = "accent"
        self.digit_lbl.config(
            text=str(digit) if SHOW_DIGIT_ON_SCREEN else "•",
            fg=self.theme_colors["accent"],
        )
        play_audio(digit)
        # progress bar
        self.bar.update_idletasks()
        self.bar.delete("all")
        self.bar.create_rectangle(0, 0, self.bar.winfo_width() * (self.i + 1) / len(self.digits), 8,
                                  fill=self.theme_colors["accent"], width=0)
        # schedule the next digit at an exact time (no drift)
        next_time = self.t_start + (self.i + 1) * INTERVAL_SECONDS
        self.job = self.after(max(1, int((next_time - time.perf_counter()) * 1000)), self.tick)

    def on_key(self, event=None):
        """Note when the participant starts and last touches the field."""
        if self.i < 1:
            return
        now = time.perf_counter()
        if self.t_first is None:
            self.t_first = now
        self.t_last = now

    def score_previous_pair(self):
        if self.i < 1:
            return
        text = self.entry.get().strip()              # whatever is in the field right now
        self.answer = int(text) if text.isdigit() else None
        self.rt = int((self.t_first - self.onset) * 1000) if self.t_first else None
        rt_last = int((self.t_last - self.onset) * 1000) if self.t_last else None

        prev, now = self.digits[self.i - 1], self.digits[self.i]
        correct_sum = prev + now
        is_correct = int(self.answer == correct_sum) if self.answer is not None else 0
        self.trials.append({"trial": self.i, "digit_prev": prev, "digit_now": now,
                            "correct_sum": correct_sum, "answer": self.answer,
                            "is_correct": is_correct,
                            "response_time_ms": self.rt,        # first keystroke
                            "last_key_ms": rt_last})            # last keystroke
        if self.practice:
            if self.answer is None:
                self.status._pasat_foreground_key = "bad"
                self.status.config(
                    text=f"missed (it was {correct_sum})",
                    fg=self.theme_colors["bad"],
                )
            elif is_correct:
                self.status._pasat_foreground_key = "good"
                self.status.config(text="correct ✓", fg=self.theme_colors["good"])
            else:
                self.status._pasat_foreground_key = "bad"
                self.status.config(
                    text=f"not quite (it was {correct_sum})",
                    fg=self.theme_colors["bad"],
                )

    # ---- screen 4: results ----
    def finish(self):
        t = self.trials
        n_ok = sum(x["is_correct"] for x in t)
        n_missed = sum(x["answer"] is None for x in t)
        n_wrong = len(t) - n_ok - n_missed
        rts = [x["response_time_ms"] for x in t if x["response_time_ms"] is not None]
        mean_rt = round(sum(rts) / len(rts)) if rts else ""
        percent = round(100 * n_ok / len(t), 1)

        saved = ""
        if not self.practice:
            summary = {
                "pasat_condition": self.info["condition"],
                "pasat_timepoint": self.info["timepoint"],
                "pasat_interval_s": INTERVAL_SECONDS,
                "pasat_mode": (
                    ("audio+screen" if SHOW_DIGIT_ON_SCREEN else "audio")
                    if audio_ready()
                    else "screen"
                ),
                "pasat_n_trials": len(t),
                "pasat_n_correct": n_ok,
                "pasat_n_wrong": n_wrong,
                "pasat_n_missed": n_missed,
                "pasat_percent_correct": percent,
                "pasat_mean_rt_ms": mean_rt,
            }
            if self.controller is None:
                saved = "Standalone PASAT results are not saved."
            else:
                finished_at = datetime.now().astimezone()
                if self.game_started_at is None:
                    raise RuntimeError("PASAT test start time was not recorded.")
                self.controller.add_game_timestamp((
                    self.game_started_at.isoformat(timespec="milliseconds"),
                    finished_at.isoformat(timespec="milliseconds"),
                ))
                self.controller.add_pasat_result(summary)
                saved = "Results will be saved with the session's game results."

        self.clear()
        label(self.main, "Practice done" if self.practice else "Finished", 32, ACCENT, True).pack(pady=(10, 4))
        label(self.main, f"{percent}%", 80, GOOD if percent >= 50 else TEXT, True).pack()
        label(self.main, "correct", 13, MUTED).pack(pady=(0, 20))
        stats = tk.Frame(self.main, bg=BG)
        stats._pasat_background_key = "background"
        stats.pack()
        for name, value in [("Correct", n_ok), ("Wrong", n_wrong), ("Missed", n_missed),
                            ("Avg. time (ms)", mean_rt if mean_rt != "" else "-")]:
            c = tk.Frame(stats, bg=CARD, padx=24, pady=16)
            c._pasat_background_key = "surface"
            c.pack(side="left", padx=8)
            label(c, str(value), 26, TEXT, True).pack()
            label(c, name, 11, MUTED).pack()
        label(self.main, saved or "Practice results are not saved.", 12, MUTED).pack(pady=20)
        row = tk.Frame(self.main, bg=BG)
        row.pack(pady=8)
        if self.practice:
            if self.controller is None:
                button(row, "Practice again", lambda: self.start_run(True), primary=False).pack(side="left", padx=8)
            button(row, "Start the real test", lambda: self.start_run(False)).pack(side="left", padx=8)
        elif self.controller is not None:
            button(row, "Continue", self.controller.game_finished).pack(side="left", padx=8)
        else:
            button(row, "New participant / run", self.show_setup, primary=False).pack(side="left", padx=8)
            button(row, "Quit", self.winfo_toplevel().destroy).pack(side="left", padx=8)
        self.apply_theme()


if __name__ == "__main__":
    root = tk.Tk()
    root.title("Breakpoint | PASAT")
    root.geometry("920x680")
    root.minsize(760, 600)
    page = PasatPage(root)
    page.pack(fill="both", expand=True)
    root.bind("<Escape>", lambda event: page.show_setup())
    root.mainloop()
