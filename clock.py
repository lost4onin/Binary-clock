"""
BCD / Binary Date Clock  ·  v2
────────────────────────────────────────────────────────────
• Resizable window — bubbles and text scale with it
• Smooth (anti-aliased) bubbles rendered with Pillow + ImageTk
• Generous spacing — labels never collide with bubbles
• Palette: mauve-clair background, dark-purple ON / mid-purple OFF
────────────────────────────────────────────────────────────
Requires: pip install pillow
"""

import tkinter as tk
from tkinter import font as tkfont
import datetime

try:
    from PIL import Image, ImageDraw, ImageTk
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

# ── Palette ───────────────────────────────────────────────────────────────────
BG          = "#D9A8F5"      # mauve clair
BUBBLE_ON   = "#2C0F45"      # deep purple  (selected)
BUBBLE_OFF  = "#5D2E8D"      # mid purple   (not selected)
BUBBLE_HOV  = "#8855BB"      # hover tint
TEXT_COL    = "#1A0030"      # dark purple for titles
LABEL_COL   = "#3A1060"      # dark purple for labels
BTN_BG      = "#2C0F45"
BTN_FG      = "#EDD9FF"
BTN_HOV     = "#5D2E8D"
INPUT_BG    = "#C090E8"
INPUT_FG    = "#1A0030"
ERR_COL     = "#880033"
SEP_COL     = "#B070D8"

# ── Layout ────────────────────────────────────────────────────────────────────
BASE_W          = 700
BASE_H          = 540
MIN_W           = 480
MIN_H           = 380

LABEL_TOP_PAD   = 32    # space above grid for field labels
LABEL_BOT_PAD   = 32    # space below grid for column sub-labels
SIDE_PAD        = 52    # left margin for bit-weight labels
RIGHT_PAD       = 20
COL_SEP_EXTRA   = 24    # extra gap between field groups


# ── Helpers ───────────────────────────────────────────────────────────────────
def int_to_bcd_nibbles(value, digits=2):
    s = f"{value:0{digits}d}"
    return [[(int(ch) >> (3 - b)) & 1 for b in range(4)] for ch in s]

def int_to_binary_col(value, rows):
    return [(value >> (rows - 1 - r)) & 1 for r in range(rows)]

def hex_to_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))


# ── Anti-aliased bubble cache ─────────────────────────────────────────────────
_bubble_cache: dict = {}

def make_bubble_photo(radius: int, fill_hex: str, bg_hex: str, scale: int = 4):
    key = (radius, fill_hex, bg_hex)
    if key in _bubble_cache:
        return _bubble_cache[key]
    if not HAS_PIL:
        return None

    sz  = max(4, radius * 2)
    big = sz * scale
    # Draw supersampled circle on transparent layer
    img  = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse([0, 0, big - 1, big - 1], fill=hex_to_rgb(fill_hex) + (255,))
    img = img.resize((sz, sz), Image.LANCZOS)

    # Composite over background so border is smooth
    bg_img = Image.new("RGBA", (sz, sz), hex_to_rgb(bg_hex) + (255,))
    result = Image.alpha_composite(bg_img, img).convert("RGB")

    photo = ImageTk.PhotoImage(result)
    _bubble_cache[key] = photo
    return photo


# ── App ───────────────────────────────────────────────────────────────────────
class BinaryClockApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("BCD / Binary Date Clock")
        self.configure(bg=BG)
        self.minsize(MIN_W, MIN_H)
        self.geometry(f"{BASE_W}x{BASE_H}")

        self.mode         = tk.StringVar(value="BCD")
        self.current_date = datetime.date.today()
        self.bubbles      = []
        self._hovered     = None
        self._photo_refs  = []   # keep Pillow images alive
        self._resize_job  = None
        self._last_size   = (BASE_W, BASE_H)

        self._build_fonts()
        self._build_header()
        self._build_canvas()
        self._build_input()
        self._build_footer()

        self._draw_clock()
        self._update_input_from_date()

        self.bind("<Configure>", self._on_resize)

    # ── Fonts ──────────────────────────────────────────────────────────────────
    def _build_fonts(self):
        self.font_title  = tkfont.Font(family="Georgia",  size=17, weight="bold")
        self.font_label  = tkfont.Font(family="Georgia",  size=11)
        self.font_btn    = tkfont.Font(family="Georgia",  size=10, weight="bold")
        self.font_input  = tkfont.Font(family="Courier",  size=13, weight="bold")
        self.font_small  = tkfont.Font(family="Courier",  size=9)
        self.font_weight = tkfont.Font(family="Courier",  size=8)

    # ── Header ─────────────────────────────────────────────────────────────────
    def _build_header(self):
        frm = tk.Frame(self, bg=BG)
        frm.pack(fill=tk.X, pady=(18, 2), padx=24)

        tk.Label(frm, text="DATE  CLOCK",
                 font=self.font_title, bg=BG, fg=TEXT_COL).pack(side=tk.LEFT)

        self.toggle_btn = tk.Button(
            frm, text="  ⇄  BCD  ", font=self.font_btn,
            bg=BTN_BG, fg=BTN_FG,
            activebackground=BTN_HOV, activeforeground=BTN_FG,
            relief=tk.FLAT, bd=0, padx=10, pady=6,
            cursor="hand2", command=self._toggle_mode
        )
        self.toggle_btn.pack(side=tk.RIGHT)

    # ── Canvas ─────────────────────────────────────────────────────────────────
    def _build_canvas(self):
        self.canvas = tk.Canvas(self, bg=BG, highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH, expand=True, padx=16, pady=4)
        self.canvas.bind("<Button-1>", self._on_canvas_click)
        self.canvas.bind("<Motion>",   self._on_canvas_hover)
        self.canvas.bind("<Leave>",    self._on_canvas_leave)

    # ── Input ──────────────────────────────────────────────────────────────────
    def _build_input(self):
        frm = tk.Frame(self, bg=BG)
        frm.pack(fill=tk.X, pady=(2, 4), padx=24)

        tk.Label(frm, text="Date  YY / MM / DD :",
                 font=self.font_label, bg=BG, fg=LABEL_COL).pack(side=tk.LEFT, padx=(0, 10))

        self.date_var = tk.StringVar()
        tk.Entry(frm, textvariable=self.date_var,
                 font=self.font_input, width=9,
                 bg=INPUT_BG, fg=INPUT_FG, insertbackground=INPUT_FG,
                 relief=tk.FLAT, bd=6
                 ).pack(side=tk.LEFT, padx=4)
        self.entry = frm.winfo_children()[-1]
        self.entry.bind("<Return>",   self._on_entry_submit)
        self.entry.bind("<FocusOut>", self._on_entry_submit)

        tk.Button(frm, text=" SET ", font=self.font_btn,
                  bg=BTN_BG, fg=BTN_FG,
                  activebackground=BTN_HOV, activeforeground=BTN_FG,
                  relief=tk.FLAT, bd=0, padx=8, pady=4,
                  cursor="hand2", command=self._on_entry_submit
                  ).pack(side=tk.LEFT, padx=8)

        self.err_label = tk.Label(frm, text="", font=self.font_small, bg=BG, fg=ERR_COL)
        self.err_label.pack(side=tk.LEFT, padx=4)

    # ── Footer ─────────────────────────────────────────────────────────────────
    def _build_footer(self):
        frm = tk.Frame(self, bg=BG)
        frm.pack(fill=tk.X, pady=(0, 12), padx=24)
        self.mode_label = tk.Label(frm, text="", font=self.font_small, bg=BG, fg=LABEL_COL)
        self.mode_label.pack(side=tk.LEFT)
        self._update_mode_label()

    def _update_mode_label(self):
        if self.mode.get() == "BCD":
            t = "BCD  ·  2 columns per field  ·  4 bits per decimal digit"
        else:
            t = "Binary  ·  YY = 7 bits    MM = 4 bits    DD = 5 bits"
        self.mode_label.config(text=t)

    # ── Toggle ─────────────────────────────────────────────────────────────────
    def _toggle_mode(self):
        nw = "BIN" if self.mode.get() == "BCD" else "BCD"
        self.mode.set(nw)
        self.toggle_btn.config(text=f"  ⇄  {nw}  ")
        self._update_mode_label()
        _bubble_cache.clear()
        self._draw_clock()

    # ── Resize ─────────────────────────────────────────────────────────────────
    def _on_resize(self, event):
        if event.widget is not self:
            return
        new = (event.width, event.height)
        if new == self._last_size:
            return
        self._last_size = new
        if self._resize_job:
            self.after_cancel(self._resize_job)
        _bubble_cache.clear()
        self._resize_job = self.after(80, self._draw_clock)

    # ── Grid metrics ───────────────────────────────────────────────────────────
    def _grid_metrics(self):
        cw = max(MIN_W, self.canvas.winfo_width())
        ch = max(MIN_H - 120, self.canvas.winfo_height())

        mode   = self.mode.get()
        n_cols = 6 if mode == "BCD" else 3
        n_rows = 4 if mode == "BCD" else 7

        usable_w = cw - SIDE_PAD - RIGHT_PAD - 2 * COL_SEP_EXTRA
        usable_h = ch - LABEL_TOP_PAD - LABEL_BOT_PAD

        r_from_w = (usable_w / n_cols) / 2 - 6
        r_from_h = (usable_h / n_rows) / 2 - 5
        r   = max(12, min(r_from_w, r_from_h, 40))
        step = r * 2 + max(10, r * 0.45)
        return int(r), step, cw, ch

    def _col_cx(self, col_idx, field_idx, r, step):
        return SIDE_PAD + r + col_idx * step + field_idx * COL_SEP_EXTRA

    def _row_cy(self, row_idx, r, step):
        return LABEL_TOP_PAD + r + row_idx * step

    # ── Bubble helpers ─────────────────────────────────────────────────────────
    def _draw_bubble(self, cx, cy, lit, row, col, r):
        cx, cy, r = int(cx), int(cy), int(r)
        color = BUBBLE_ON if lit else BUBBLE_OFF
        photo = make_bubble_photo(r, color, BG)
        if photo:
            self._photo_refs.append(photo)
            iid = self.canvas.create_image(cx, cy, image=photo, anchor=tk.CENTER)
        else:
            iid = self.canvas.create_oval(
                cx - r, cy - r, cx + r, cy + r, fill=color, outline="")
        self.bubbles.append({
            "cx": cx, "cy": cy, "row": row, "col": col,
            "id": iid, "lit": lit, "r": r,
            "use_img": bool(photo)
        })

    def _set_color(self, b, color):
        r = b["r"]
        if b["use_img"]:
            photo = make_bubble_photo(r, color, BG)
            if photo:
                self._photo_refs.append(photo)
                self.canvas.itemconfig(b["id"], image=photo)
        else:
            self.canvas.itemconfig(b["id"], fill=color)

    # ── Label helpers ──────────────────────────────────────────────────────────
    def _field_label(self, cx, cy_first, text, r):
        self.canvas.create_text(cx, cy_first - r - 14,
                                text=text, fill=TEXT_COL,
                                font=self.font_label, anchor=tk.CENTER)

    def _col_label(self, cx, cy_last, text, r):
        self.canvas.create_text(cx, cy_last + r + 14,
                                text=text, fill=LABEL_COL,
                                font=self.font_weight, anchor=tk.CENTER)

    def _separator(self, x, ch, r):
        self.canvas.create_line(
            x, LABEL_TOP_PAD - r,
            x, ch - LABEL_BOT_PAD + r,
            fill=SEP_COL, width=1, dash=(4, 6))

    # ── Draw BCD ───────────────────────────────────────────────────────────────
    def _draw_bcd(self, yy, mm, dd):
        r, step, cw, ch = self._grid_metrics()
        rows = 4
        fields = [("YY", int_to_bcd_nibbles(yy, 2)),
                  ("MM", int_to_bcd_nibbles(mm, 2)),
                  ("DD", int_to_bcd_nibbles(dd, 2))]

        # bit-weight labels
        for row, w in enumerate([8, 4, 2, 1]):
            self.canvas.create_text(
                SIDE_PAD - r - 10,
                self._row_cy(row, r, step),
                text=str(w), fill=LABEL_COL, font=self.font_weight, anchor=tk.E)

        col_idx = 0
        for f_idx, (label, nibbles) in enumerate(fields):
            xs = []
            for nib_idx, nib in enumerate(nibbles):
                cx = self._col_cx(col_idx, f_idx, r, step)
                xs.append(cx)
                for row in range(rows):
                    cy = self._row_cy(row, r, step)
                    self._draw_bubble(cx, cy, bool(nib[row]), row, col_idx, r)
                self._col_label(cx, self._row_cy(rows - 1, r, step),
                                "×10" if nib_idx == 0 else "×1", r)
                col_idx += 1

            mid = (xs[0] + xs[-1]) / 2
            self._field_label(mid, self._row_cy(0, r, step), label, r)

            if f_idx < 2:
                self._separator(xs[-1] + step / 2 + COL_SEP_EXTRA / 2, ch, r)

    # ── Draw Binary ────────────────────────────────────────────────────────────
    def _draw_binary(self, yy, mm, dd):
        r, step, cw, ch = self._grid_metrics()
        field_defs = [("YY", yy, 7), ("MM", mm, 4), ("DD", dd, 5)]
        max_rows = 7

        for row in range(max_rows):
            w = 2 ** (max_rows - 1 - row)
            self.canvas.create_text(
                SIDE_PAD - r - 10,
                self._row_cy(row, r, step),
                text=str(w), fill=LABEL_COL, font=self.font_weight, anchor=tk.E)

        for f_idx, (label, value, bits) in enumerate(field_defs):
            cx  = self._col_cx(f_idx, f_idx, r, step)
            pad = max_rows - bits
            col_bits = int_to_binary_col(value, bits)

            self._field_label(cx, self._row_cy(0, r, step), label, r)

            for row in range(max_rows):
                cy = self._row_cy(row, r, step)
                if row < pad:
                    self.canvas.create_oval(
                        cx - r, cy - r, cx + r, cy + r,
                        fill=BG, outline=SEP_COL, width=2)
                else:
                    self._draw_bubble(cx, cy, bool(col_bits[row - pad]),
                                      row - pad, f_idx, r)

            if f_idx < 2:
                self._separator(cx + step / 2 + COL_SEP_EXTRA / 2, ch, r)

    # ── Main draw ──────────────────────────────────────────────────────────────
    def _draw_clock(self):
        self.canvas.delete("all")
        self.bubbles.clear()
        self._photo_refs.clear()
        self._hovered = None

        d  = self.current_date
        yy = d.year % 100
        mm = d.month
        dd = d.day

        if self.mode.get() == "BCD":
            self._draw_bcd(yy, mm, dd)
        else:
            self._draw_binary(yy, mm, dd)

    # ── Hover ──────────────────────────────────────────────────────────────────
    def _bubble_at(self, x, y):
        for b in self.bubbles:
            dx = x - b["cx"]; dy = y - b["cy"]
            if dx*dx + dy*dy <= b["r"]**2:
                return b
        return None

    def _on_canvas_hover(self, event):
        b = self._bubble_at(event.x, event.y)
        if b is self._hovered:
            return
        if self._hovered:
            prev = self._hovered
            self._set_color(prev, BUBBLE_ON if prev["lit"] else BUBBLE_OFF)
        self._hovered = b
        if b:
            self._set_color(b, BUBBLE_HOV)
        self.canvas.config(cursor="hand2" if b else "")

    def _on_canvas_leave(self, event):
        if self._hovered:
            b = self._hovered
            self._set_color(b, BUBBLE_ON if b["lit"] else BUBBLE_OFF)
            self._hovered = None
        self.canvas.config(cursor="")

    # ── Click ──────────────────────────────────────────────────────────────────
    def _on_canvas_click(self, event):
        b = self._bubble_at(event.x, event.y)
        if not b:
            return
        b["lit"] = not b["lit"]
        self._hovered = b
        self._set_color(b, BUBBLE_HOV)
        self._update_date_from_bubbles()
        self._update_input_from_date()

    # ── Date from bubbles ──────────────────────────────────────────────────────
    def _update_date_from_bubbles(self):
        if self.mode.get() == "BCD":
            self._date_from_bcd()
        else:
            self._date_from_binary()

    def _date_from_bcd(self):
        col_bits = {}
        for b in self.bubbles:
            col_bits.setdefault(b["col"], [0]*4)[b["row"]] = 1 if b["lit"] else 0

        def nv(c):
            nb = col_bits.get(c, [0]*4)
            return sum(nb[r] * (2 ** (3 - r)) for r in range(4))

        self._try_set_date(nv(0)*10 + nv(1), nv(2)*10 + nv(3), nv(4)*10 + nv(5))

    def _date_from_binary(self):
        field_bits = {0: 7, 1: 4, 2: 5}
        col_data   = {0: {}, 1: {}, 2: {}}
        for b in self.bubbles:
            c = b["col"]
            if c in col_data:
                col_data[c][b["row"]] = 1 if b["lit"] else 0

        def cv(c):
            n = field_bits[c]
            d = col_data[c]
            bits = [d.get(r, 0) for r in range(n)]
            return sum(bits[r] * (2 ** (n - 1 - r)) for r in range(n))

        self._try_set_date(cv(0), cv(1), cv(2))

    def _try_set_date(self, yy, mm, dd):
        try:
            self.current_date = datetime.date(2000 + yy, mm, dd)
            self.err_label.config(text="")
        except ValueError:
            self.err_label.config(text=f"  ✕  {yy:02d}/{mm:02d}/{dd:02d}  is not valid")

    # ── Input ──────────────────────────────────────────────────────────────────
    def _update_input_from_date(self):
        d = self.current_date
        self.date_var.set(f"{d.year%100:02d}/{d.month:02d}/{d.day:02d}")

    def _on_entry_submit(self, event=None):
        raw   = self.date_var.get().strip().replace("-", "/").replace(".", "/")
        parts = raw.split("/")
        if len(parts) != 3:
            self.err_label.config(text="  Use  YY/MM/DD")
            return
        try:
            yy, mm, dd = int(parts[0]), int(parts[1]), int(parts[2])
            self.current_date = datetime.date(2000 + yy, mm, dd)
            self.err_label.config(text="")
            _bubble_cache.clear()
            self._draw_clock()
        except (ValueError, OverflowError):
            self.err_label.config(text="  ✕  Invalid date")


# ── Entry point ────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    if not HAS_PIL:
        import sys, subprocess
        print("Installing Pillow for smooth bubbles …")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pillow", "-q"])
        from PIL import Image, ImageDraw, ImageTk
        HAS_PIL = True

    app = BinaryClockApp()
    app.mainloop()