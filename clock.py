"""
BCD / Binary Date Clock
- Displays date (YY / MM / DD) as a bubble grid
- Toggle between BCD and Pure Binary modes
- Click bubbles to set date, or type date in input field
- Visual style inspired by the reference image: blue background, white/dim circles
"""

import tkinter as tk
from tkinter import font as tkfont
import datetime

# ── Palette ───────────────────────────────────────────────────────────────────
BG          = "#3355DD"
BUBBLE_ON   = "#FFFFFF"
BUBBLE_OFF  = "#5577EE"
BUBBLE_HOV  = "#AABBFF"
TEXT_COL    = "#FFFFFF"
LABEL_COL   = "#CCDDFF"
BTN_ON_BG   = "#FFFFFF"
BTN_ON_FG   = "#3355DD"
BTN_OFF_BG  = "#5577EE"
BTN_OFF_FG  = "#CCDDFF"
INPUT_BG    = "#4466EE"
INPUT_FG    = "#FFFFFF"
ERR_COL     = "#FF6688"

BUBBLE_R    = 28          # radius of each bubble
BUBBLE_PAD  = 14          # padding between bubbles
COL_PAD     = 28          # extra padding between columns

# ── BCD helpers ───────────────────────────────────────────────────────────────
def int_to_bcd_nibbles(value, digits=2):
    """Return list of 4-bit nibbles (MSB first) for each decimal digit."""
    result = []
    s = f"{value:0{digits}d}"
    for ch in s:
        d = int(ch)
        result.append([(d >> (3 - b)) & 1 for b in range(4)])
    return result  # list of [bit3,bit2,bit1,bit0] per digit

def bcd_nibbles_to_int(nibbles):
    """Convert list of 4-bit nibbles back to integer."""
    s = ""
    for nib in nibbles:
        val = sum(nib[b] * (2 ** (3 - b)) for b in range(4))
        s += str(val)
    return int(s)

# ── Pure Binary helpers ────────────────────────────────────────────────────────
def int_to_binary_col(value, rows):
    """Return list of bits (MSB first, length=rows) for a single value."""
    bits = [(value >> (rows - 1 - r)) & 1 for r in range(rows)]
    return bits

def binary_col_to_int(bits):
    n = len(bits)
    return sum(bits[r] * (2 ** (n - 1 - r)) for r in range(n))

# ── Main App ──────────────────────────────────────────────────────────────────
class BinaryClockApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("BCD / Binary Date Clock")
        self.configure(bg=BG)
        self.resizable(False, False)

        # State
        self.mode = tk.StringVar(value="BCD")   # "BCD" or "BIN"
        self.current_date = datetime.date.today()

        # Build UI
        self._build_fonts()
        self._build_header()
        self._build_canvas()
        self._build_input()
        self._build_footer()

        self._draw_clock()
        self._update_input_from_date()

    # ── Fonts ──────────────────────────────────────────────────────────────────
    def _build_fonts(self):
        self.font_title  = tkfont.Font(family="Courier", size=18, weight="bold")
        self.font_label  = tkfont.Font(family="Courier", size=12)
        self.font_btn    = tkfont.Font(family="Courier", size=11, weight="bold")
        self.font_input  = tkfont.Font(family="Courier", size=14)
        self.font_small  = tkfont.Font(family="Courier", size=10)

    # ── Header ─────────────────────────────────────────────────────────────────
    def _build_header(self):
        frm = tk.Frame(self, bg=BG)
        frm.pack(pady=(20, 4))

        tk.Label(frm, text="DATE CLOCK", font=self.font_title,
                 bg=BG, fg=TEXT_COL).pack(side=tk.LEFT, padx=16)

        # Toggle button
        self.toggle_btn = tk.Button(
            frm, text="⇄  BCD", font=self.font_btn,
            bg=BTN_ON_BG, fg=BTN_ON_FG,
            activebackground=BUBBLE_HOV, activeforeground=BTN_ON_FG,
            relief=tk.FLAT, bd=0, padx=14, pady=6, cursor="hand2",
            command=self._toggle_mode
        )
        self.toggle_btn.pack(side=tk.LEFT, padx=8)

    # ── Canvas ─────────────────────────────────────────────────────────────────
    def _build_canvas(self):
        # We need enough columns:
        #   BCD mode:  YY=2×4, MM=2×4, DD=2×4  → 6 columns, 4 rows
        #   BIN mode:  YY=1×7, MM=1×4, DD=1×5  → 3 columns, 7 rows
        # Canvas sized for BCD (wider); BIN uses fewer cols but more rows
        self.cols_bcd = 6   # 2 per field × 3 fields
        self.rows_bcd = 4
        self.cols_bin = 3   # 1 per field
        self.rows_bin = 7   # enough for YY up to 99 → 7 bits

        # Canvas large enough for BCD layout
        cw = self._canvas_width()
        ch = self._canvas_height()
        self.canvas = tk.Canvas(self, width=cw, height=ch, bg=BG,
                                highlightthickness=0)
        self.canvas.pack(padx=30, pady=10)
        self.canvas.bind("<Button-1>", self._on_canvas_click)
        self.canvas.bind("<Motion>",   self._on_canvas_hover)

        # Remember bubble positions for hit-testing
        self.bubbles = []   # list of {cx, cy, row, col, canvas_id, …}
        self.hover_col = None
        self.hover_row = None

    def _canvas_width(self):
        cols = max(self.cols_bcd, self.cols_bin)
        # account for extra separator gaps between fields
        return cols * (2*BUBBLE_R + BUBBLE_PAD) + 2*COL_PAD + BUBBLE_PAD + 30

    def _canvas_height(self):
        rows = max(self.rows_bcd, self.rows_bin)
        return rows * (2*BUBBLE_R + BUBBLE_PAD) + BUBBLE_PAD + 50  # +50 for col labels

    # ── Input row ─────────────────────────────────────────────────────────────
    def _build_input(self):
        frm = tk.Frame(self, bg=BG)
        frm.pack(pady=(0, 10))

        tk.Label(frm, text="Date (YY/MM/DD):", font=self.font_label,
                 bg=BG, fg=LABEL_COL).pack(side=tk.LEFT, padx=(0, 8))

        self.date_var = tk.StringVar()
        self.entry = tk.Entry(frm, textvariable=self.date_var,
                              font=self.font_input, width=10,
                              bg=INPUT_BG, fg=INPUT_FG,
                              insertbackground=INPUT_FG,
                              relief=tk.FLAT, bd=4)
        self.entry.pack(side=tk.LEFT, padx=4)
        self.entry.bind("<Return>", self._on_entry_submit)
        self.entry.bind("<FocusOut>", self._on_entry_submit)

        self.set_btn = tk.Button(frm, text="SET", font=self.font_btn,
                                 bg=BTN_ON_BG, fg=BTN_ON_FG,
                                 activebackground=BUBBLE_HOV,
                                 relief=tk.FLAT, bd=0, padx=10, pady=4,
                                 cursor="hand2",
                                 command=self._on_entry_submit)
        self.set_btn.pack(side=tk.LEFT, padx=6)

        self.err_label = tk.Label(frm, text="", font=self.font_small,
                                  bg=BG, fg=ERR_COL)
        self.err_label.pack(side=tk.LEFT, padx=6)

    # ── Footer ─────────────────────────────────────────────────────────────────
    def _build_footer(self):
        frm = tk.Frame(self, bg=BG)
        frm.pack(pady=(0, 16))
        self.mode_label = tk.Label(frm, text="", font=self.font_small,
                                   bg=BG, fg=LABEL_COL)
        self.mode_label.pack()
        self._update_mode_label()

    def _update_mode_label(self):
        if self.mode.get() == "BCD":
            txt = "BCD mode  ·  each column = one decimal digit  ·  4 bits per digit"
        else:
            txt = "Binary mode  ·  YY=7 bits  ·  MM=4 bits  ·  DD=5 bits"
        self.mode_label.config(text=txt)

    # ── Toggle ─────────────────────────────────────────────────────────────────
    def _toggle_mode(self):
        if self.mode.get() == "BCD":
            self.mode.set("BIN")
            self.toggle_btn.config(text="⇄  BIN")
        else:
            self.mode.set("BCD")
            self.toggle_btn.config(text="⇄  BCD")
        self._update_mode_label()
        self._draw_clock()

    # ── Drawing ────────────────────────────────────────────────────────────────
    def _draw_clock(self):
        self.canvas.delete("all")
        self.bubbles.clear()

        yy = self.current_date.year % 100
        mm = self.current_date.month
        dd = self.current_date.day

        if self.mode.get() == "BCD":
            self._draw_bcd(yy, mm, dd)
        else:
            self._draw_binary(yy, mm, dd)

    def _col_x(self, col_index, col_gap_before):
        """X center for bubble column, accounting for separator gaps."""
        step = 2*BUBBLE_R + BUBBLE_PAD
        return BUBBLE_PAD + BUBBLE_R + col_index * step + col_gap_before * COL_PAD

    def _row_y(self, row_index, total_rows):
        """Y center for bubble row (top-aligned, bottom row = row 0 visual)."""
        step = 2*BUBBLE_R + BUBBLE_PAD
        # visually MSB at top
        return BUBBLE_PAD + BUBBLE_R + row_index * step

    def _draw_bubble(self, cx, cy, lit, row, col, tag="bubble"):
        color = BUBBLE_ON if lit else BUBBLE_OFF
        r = BUBBLE_R
        oid = self.canvas.create_oval(
            cx - r, cy - r, cx + r, cy + r,
            fill=color, outline="", tags=tag
        )
        self.bubbles.append({
            "cx": cx, "cy": cy, "row": row, "col": col,
            "id": oid, "lit": lit
        })

    def _draw_col_label(self, cx, y_bottom, text):
        self.canvas.create_text(cx, y_bottom + BUBBLE_R + 14,
                                text=text, fill=TEXT_COL,
                                font=self.font_label, anchor=tk.CENTER)

    def _draw_field_label(self, cx_start, cx_end, y_top, text):
        cx = (cx_start + cx_end) / 2
        self.canvas.create_text(cx, y_top - BUBBLE_R - 10,
                                text=text, fill=LABEL_COL,
                                font=self.font_small, anchor=tk.CENTER)

    # ── BCD drawing ───────────────────────────────────────────────────────────
    def _draw_bcd(self, yy, mm, dd):
        rows = self.rows_bcd   # 4
        step_y = 2*BUBBLE_R + BUBBLE_PAD

        fields = [
            ("YY", int_to_bcd_nibbles(yy, 2)),
            ("MM", int_to_bcd_nibbles(mm, 2)),
            ("DD", int_to_bcd_nibbles(dd, 2)),
        ]

        col_index = 0
        gap_count = 0   # separators inserted before this field
        for f_idx, (label, nibbles) in enumerate(fields):
            gap_count = f_idx   # one gap per field boundary
            col_xs = []
            for nib_idx, nib in enumerate(nibbles):
                cx = self._col_x(col_index, gap_count)
                col_xs.append(cx)
                for row in range(rows):
                    bit = nib[row]
                    cy = self._row_y(row, rows)
                    self._draw_bubble(cx, cy, bool(bit), row, col_index)
                # column label: bit weight
                cy_last = self._row_y(rows - 1, rows)
                self._draw_col_label(cx, cy_last, str(2 ** (1 - nib_idx) if nib_idx < 2 else ""))
                col_index += 1

            # field label
            cy_top = self._row_y(0, rows)
            self._draw_field_label(col_xs[0], col_xs[-1], cy_top, label)

        # draw bit weight labels on left (rows 0..3 = 8,4,2,1)
        weights = [8, 4, 2, 1]
        for r in range(rows):
            cy = self._row_y(r, rows)
            self.canvas.create_text(14, cy, text=str(weights[r]),
                                    fill=LABEL_COL, font=self.font_small,
                                    anchor=tk.CENTER)

    # ── Binary drawing ────────────────────────────────────────────────────────
    def _draw_binary(self, yy, mm, dd):
        # YY: 7 bits (0-99), MM: 4 bits (1-12), DD: 5 bits (1-31)
        field_defs = [
            ("YY", yy,  7),
            ("MM", mm,  4),
            ("DD", dd,  5),
        ]
        max_rows = max(bits for _, _, bits in field_defs)

        for f_idx, (label, value, bits) in enumerate(field_defs):
            cx = self._col_x(f_idx, f_idx)
            col_bits = int_to_binary_col(value, bits)
            # pad at top so MSB aligns to row (max_rows - bits)
            pad = max_rows - bits
            col_xs = [cx]

            for row in range(max_rows):
                if row < pad:
                    # empty / unused row — draw dim greyed bubble
                    cy = self._row_y(row, max_rows)
                    self.canvas.create_oval(
                        cx - BUBBLE_R, cy - BUBBLE_R,
                        cx + BUBBLE_R, cy + BUBBLE_R,
                        fill=BG, outline=BUBBLE_OFF, width=2
                    )
                else:
                    bit_idx = row - pad
                    bit = col_bits[bit_idx]
                    cy = self._row_y(row, max_rows)
                    self._draw_bubble(cx, cy, bool(bit), row - pad, f_idx)

            # field label at top
            cy_top = self._row_y(pad, max_rows)
            self.canvas.create_text(cx, self._row_y(0, max_rows) - BUBBLE_R - 10,
                                    text=label, fill=LABEL_COL,
                                    font=self.font_small, anchor=tk.CENTER)
            # column label at bottom
            cy_last = self._row_y(max_rows - 1, max_rows)
            self._draw_col_label(cx, cy_last, label)

        # draw bit weight labels on left
        for f_idx, (_, _, bits) in enumerate(field_defs):
            cx = self._col_x(f_idx, f_idx)
            pad = max_rows - bits
            for r in range(bits):
                weight = 2 ** (bits - 1 - r)
                cy = self._row_y(pad + r, max_rows)
            # just label leftmost column
        max_bits = 7
        for r in range(max_bits):
            weight = 2 ** (max_bits - 1 - r)
            cy = self._row_y(r, max_rows)
            self.canvas.create_text(14, cy, text=str(weight),
                                    fill=LABEL_COL, font=self.font_small,
                                    anchor=tk.CENTER)

    # ── Interaction: hover ─────────────────────────────────────────────────────
    def _on_canvas_hover(self, event):
        for b in self.bubbles:
            dx = event.x - b["cx"]
            dy = event.y - b["cy"]
            if dx*dx + dy*dy <= BUBBLE_R*BUBBLE_R:
                self.canvas.itemconfig(b["id"],
                    fill=BUBBLE_HOV if not b["lit"] else BUBBLE_ON)
            else:
                self.canvas.itemconfig(b["id"],
                    fill=BUBBLE_ON if b["lit"] else BUBBLE_OFF)

    # ── Interaction: click ─────────────────────────────────────────────────────
    def _on_canvas_click(self, event):
        for b in self.bubbles:
            dx = event.x - b["cx"]
            dy = event.y - b["cy"]
            if dx*dx + dy*dy <= BUBBLE_R*BUBBLE_R:
                b["lit"] = not b["lit"]
                self.canvas.itemconfig(b["id"],
                    fill=BUBBLE_ON if b["lit"] else BUBBLE_OFF)
                self._update_date_from_bubbles()
                self._update_input_from_date()
                return

    def _update_date_from_bubbles(self):
        if self.mode.get() == "BCD":
            self._date_from_bcd_bubbles()
        else:
            self._date_from_binary_bubbles()

    def _date_from_bcd_bubbles(self):
        # columns 0-1 = YY, 2-3 = MM, 4-5 = DD
        # each column = 4 bits (rows 0-3, MSB at row 0)
        col_bits = {}
        for b in self.bubbles:
            c = b["col"]
            r = b["row"]
            if c not in col_bits:
                col_bits[c] = [0]*4
            col_bits[c][r] = 1 if b["lit"] else 0

        def nibble_val(c):
            nib = col_bits.get(c, [0]*4)
            return sum(nib[r] * (2 ** (3 - r)) for r in range(4))

        d0, d1 = nibble_val(0), nibble_val(1)
        d2, d3 = nibble_val(2), nibble_val(3)
        d4, d5 = nibble_val(4), nibble_val(5)

        yy = d0 * 10 + d1
        mm = d2 * 10 + d3
        dd = d4 * 10 + d5

        self._try_set_date(yy, mm, dd)

    def _date_from_binary_bubbles(self):
        # col 0=YY(7bits), col 1=MM(4bits), col 2=DD(5bits)
        field_bits = {0: 7, 1: 4, 2: 5}
        col_data = {0: [], 1: [], 2: []}

        for b in self.bubbles:
            c = b["col"]
            if c in col_data:
                col_data[c].append((b["row"], 1 if b["lit"] else 0))

        def col_val(c):
            entries = sorted(col_data[c], key=lambda x: x[0])
            bits_n = field_bits[c]
            bits = [0] * bits_n
            for row, val in entries:
                if 0 <= row < bits_n:
                    bits[row] = val
            return sum(bits[r] * (2 ** (bits_n - 1 - r)) for r in range(bits_n))

        yy = col_val(0)
        mm = col_val(1)
        dd = col_val(2)
        self._try_set_date(yy, mm, dd)

    def _try_set_date(self, yy, mm, dd):
        try:
            year = 2000 + yy
            date = datetime.date(year, mm, dd)
            self.current_date = date
            self.err_label.config(text="")
        except ValueError:
            self.err_label.config(text=f"Invalid: {yy:02d}/{mm:02d}/{dd:02d}")

    # ── Input field ────────────────────────────────────────────────────────────
    def _update_input_from_date(self):
        yy = self.current_date.year % 100
        mm = self.current_date.month
        dd = self.current_date.day
        self.date_var.set(f"{yy:02d}/{mm:02d}/{dd:02d}")

    def _on_entry_submit(self, event=None):
        raw = self.date_var.get().strip().replace("-", "/").replace(".", "/")
        parts = raw.split("/")
        if len(parts) != 3:
            self.err_label.config(text="Use YY/MM/DD format")
            return
        try:
            yy, mm, dd = int(parts[0]), int(parts[1]), int(parts[2])
            year = 2000 + yy
            self.current_date = datetime.date(year, mm, dd)
            self.err_label.config(text="")
            self._draw_clock()
        except (ValueError, OverflowError):
            self.err_label.config(text="Invalid date")


if __name__ == "__main__":
    app = BinaryClockApp()
    app.mainloop()