"""Local Windows monitor. Closing the window leaves the independent recorder running."""
import json
import queue
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import messagebox, ttk

from .execution import CONFIRMATIONS
from .strategy import SIZES
from .terminal import ENV, ROOT

CREAM, DARK, MUTED = "#f3f1e6", "#14191c", "#515b59"
ORANGE, LIME, PAPER = "#ff632c", "#d4f732", "#e3e4d6"


def pair_result(pair):
    status = pair["status"]
    if status == "CLOSED":
        lines = [f"Last demo pair closed    ·    Net ${float(pair['net_usd']):+.2f}"
                 f"    ·    Entries {pair['fill_gap_ms']} ms apart"]
    else:
        lines = [f"Last demo pair    ·    {status}"]
    for side, leg in zip(("BUY", "SELL"), pair.get("legs", [])):
        message = f"{side:<5} {leg['status']}"
        if "volume" in leg:
            message += f"    {leg['volume']:.2f} lots"
        if "net_usd" in leg:
            message += f"    Net ${float(leg['net_usd']):+.2f}"
        lines.append(message)
    return "\n".join(lines)


def details(data):
    """Show the quote time beside the proposed prices so they can't be mistaken for fills."""
    if data.get("last_pair"):
        return pair_result(data["last_pair"]) + "\n\nUse Preview BUY + SELL for current prices and margin."
    if "legs" in data:
        return pair_result(data)
    facts = data.get("last_preview", data)
    if not facts.get("plan"):
        return data.get("status") if set(data) == {"status"} else json.dumps(data, indent=2)
    costs = float(facts["pair_spread_usd"]) + float(facts["estimated_pair_fees_usd"])
    title = "Recorded preview" if "last_preview" in data else "Current check"
    lines = [
        f"{title}   /   {facts['quote_at'][:19].replace('T', ' ')} UTC    ·    No order sent",
        f"{facts['symbol']}   ·   Balance ${float(facts['balance']):.2f}   ·   "
        f"Leverage 1:{facts['leverage']}   ·   Combined margin ${float(facts['combined_margin_usd']):.2f}",
        f"Pair spread ${float(facts['pair_spread_usd']):.2f}   +   "
        f"Estimated fees ${float(facts['estimated_pair_fees_usd']):.2f}   =   ${costs:.2f}",
        "",
        "Side      Lots         Entry          Stop         Target",
    ]
    for row in facts["plan"]:
        lines.append(f"{row['side']:<9} {row['volume']:<6} {float(row['price']):>12.3f}"
                     f" {float(row['sl']):>13.3f} {float(row['tp']):>14.3f}")
    checks = facts.get("broker_checks", [])
    count = sum(c["check_passed"] for c in checks)
    labels = {"P3 terminal Algo Trading disabled": "Click Show P3 MT5 to find the demo's Algo Trading switch.",
              "P2_DEMO_BROKER_CHECK_REJECTED": "MT5 rejected an order check.",
              "P2_DEMO_BROKER_RISK_LIMIT": "The estimated loss exceeds the P3 limit.",
              "P2_DEMO_COMBINED_MARGIN_LIMIT": "Insufficient margin for both legs and estimated loss"}
    if any(c.get("retcode") == 10019 for c in checks):
        labels["P2_DEMO_BROKER_CHECK_REJECTED"] = "MT5 reported insufficient funds (10019)."
    reasons = dict.fromkeys(labels.get(x, x) for x in facts["demo_blockers"])
    if "estimated_risk_usd" in facts:
        required = float(facts["combined_margin_usd"]) + float(facts["estimated_risk_usd"])
        lines.append(f"Free margin ${float(facts['free_margin_usd']):.2f}   ·   "
                     f"Stops, fees and slippage allowance ${float(facts['estimated_risk_usd']):.2f}"
                     f"   ·   Total needed ~${required:.2f}")
    lines.extend(["", f"Individual MT5 checks passed   {count}/2" if checks else "MT5 checks skipped",
                  "\n".join(reasons) or "Checks passed. Place demo pair requires confirmation."])
    if data.get("shadow_previews"):
        lines.append(f"Previews {data['shadow_previews']}   ·   Completed pairs {data['completed']}"
                     f"   ·   Wins {data['winners']}   ·   Losses {data['losses']}")
    return "\n".join(lines)


def duration(seconds):
    hours, rem = divmod(seconds, 3600)
    return f"{hours:02d}h {rem // 60:02d}m {rem % 60:02d}s"


class Monitor:
    def __init__(self, window, run, error):
        self.window, self.run, self.error = window, run, error
        window.title("TradeHum   /   P3 demo lab")
        window.configure(bg=CREAM)
        window.minsize(810, 595)
        window.option_add("*Font", "{Segoe UI} 10")
        self.messages = queue.Queue()
        self.show_report = True
        self.busy = False
        self.next_sync = 0
        self.buttons = {}
        self.paused = False
        top = tk.Frame(window, bg=DARK, padx=24, pady=15)
        top.pack(fill="x")
        self.label(top, "TradeHum   /   P3", LIME, 10)
        self.status = self.label(top, "Exness Zero   ·   XAUUSD", CREAM, 19)
        body = tk.Frame(window, bg=CREAM, padx=24, pady=15)
        body.pack(fill="both", expand=True)
        self.info = self.label(body, "Local demo only", DARK, 11)
        ttk.Style(window).theme_use("clam")
        ttk.Style(window).configure("P3.Horizontal.TProgressbar", background=ORANGE,
                                   troughcolor=PAPER, borderwidth=0)
        self.bar = ttk.Progressbar(body, style="P3.Horizontal.TProgressbar", maximum=86400)
        self.bar.pack(fill="x", pady=(7, 12))
        row = tk.Frame(body, bg=CREAM)
        row.pack(fill="x")
        self.values = []
        for i, title in enumerate(("Quote changes", "Broker ticks", "Mean spread / oz", "Net P/L")):
            row.columnconfigure(i, weight=1, uniform="stat")
            box = tk.Frame(row, bg=PAPER, padx=12, pady=9)
            box.grid(row=0, column=i, sticky="ew", padx=(0 if not i else 5, 0))
            self.label(box, title, MUTED, 9)
            self.values.append(self.label(box, "—", DARK, 15))
        self.latest = self.label(body, "Waiting for the first observation", MUTED, 10)
        controls = tk.Frame(body, bg=CREAM, pady=10)
        controls.pack(fill="x")
        for label, action in [("Show P3 MT5", "show"), ("Record quotes", "record"),
                              ("Stop recording", "stop"), ("Report", "report"),
                              ("Check fills", "reconcile"),
                              ("Credentials", "credentials")]:
            self.button(controls, label, action)
        self.text = tk.Text(body, wrap="word", bg=DARK, fg=CREAM, relief="flat",
                            font=("Consolas", 10), height=10, padx=16, pady=10)
        scroll = ttk.Scrollbar(self.text, command=self.text.yview)
        scroll.pack(side="right", fill="y")
        self.text.configure(yscrollcommand=scroll.set, state="disabled")
        self.text.pack(fill="both", expand=True)
        footer = tk.Frame(body, bg=CREAM, pady=8)
        footer.pack(fill="x")
        self.label(footer, "Lots per side", MUTED, 10).pack(side="left", padx=(0, 5))
        self.size = ttk.Combobox(footer, state="readonly", values=SIZES, width=6)
        self.size.current(0)
        self.size.pack(side="left", padx=(0, 10))
        self.size.bind("<<ComboboxSelected>>", lambda _: self.perform("check"))
        self.button(footer, "Preview BUY + SELL", "check")
        self.button(footer, "Place demo pair…", "demo")
        self.button(footer, "Pause entries", "pause")
        self.hint = self.label(body, "Preview sends no orders.", MUTED, 10)
        self.render("Use Preview BUY + SELL to check the connection, quotes and margin.")
        self.refresh()

    @staticmethod
    def label(parent, value, color, size):
        label = tk.Label(parent, bg=parent["bg"], fg=color, text=value, anchor="w",
                         font=("Segoe UI", size, "bold" if size >= 11 else "normal"))
        label.pack(fill="x", pady=1)
        return label

    def button(self, parent, title, action):
        btn = tk.Button(parent, text=title, relief="flat", bd=0, fg=DARK, padx=12, pady=6,
                        bg=ORANGE if action == "demo" else PAPER, activebackground=LIME,
                        cursor="hand2", command=lambda: self.perform(action))
        btn.pack(side="left", padx=(0, 6))
        self.buttons[action] = btn

    def render(self, text):
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.insert("end", text)
        self.text.configure(state="disabled")

    def perform(self, action, *, confirmed=False):
        if self.busy:
            return
        if action == "credentials":
            subprocess.Popen(["notepad.exe", str(ENV)])
            return
        if action == "pause" and self.paused:
            action = "resume"
        if action == "report":
            self.show_report = True
            self.render("Reading latest report…")
            return
        lots = self.size.get()
        review = action == "demo" and not confirmed
        if review:
            action = "check"
        self.busy = True
        self.size.configure(state="disabled")
        if action != "sync":
            self.show_report = action == "record"
            self.render("Checking…" if action != "demo" else "Checking demo order permissions…")

        def process():
            try:
                if action == "record":
                    subprocess.Popen([sys.executable, "-m", "p3", "record", "--seconds", "172800",
                                      "--lots", lots],
                                     cwd=ROOT, creationflags=subprocess.CREATE_NO_WINDOW)
                    result = {"status": "Starting the separate recorder. Wait for RECORDING above."}
                else:
                    token = CONFIRMATIONS[lots] if action == "demo" and confirmed else None
                    result = self.run(action, approval=token, lots=lots)
                self.messages.put((result, review, action))
            except Exception as exc:
                self.messages.put(({"status": self.error(exc)}, False, action))
        threading.Thread(target=process, daemon=False).start()

    def refresh(self):
        if not self.messages.empty():
            result, review, action = self.messages.get()
            if action != "sync" or result.get("status") == "CLOSED":
                self.render(details(result))
            if action in {"demo", "reconcile", "sync"}:
                self.next_sync = time.monotonic() + 10
            self.busy = False
            self.size.configure(state="readonly")
            if review and not result["demo_blockers"]:
                amount = result["plan"][0]["volume"]
                if amount == self.size.get() and messagebox.askyesno(
                    "Confirm one Exness demo pair",
                    f"Send one {amount} lot BUY and one {amount} lot SELL on XAUUSD?\n\n"
                    f"Combined margin estimate  ${float(result['combined_margin_usd']):.2f}\n"
                    f"Estimated fees  ${float(result['estimated_pair_fees_usd']):.2f}\n"
                    f"Stops, fees and slippage allowance  ${float(result['estimated_risk_usd']):.2f}\n"
                    "Planned stop  $10 each. Actual fills and losses may differ.\n\n"
                    "P3 may close an unmatched position. No automatic repeat.",
                    default="no", parent=self.window
                ):
                    self.perform("demo", confirmed=True)
        running, eligible = False, False
        try:
            data = self.run("report")
            signal = data["monitor"]
            if self.show_report and (data["last_preview"] or data["last_pair"]) and not self.busy:
                self.render(details(data))
            running = signal["status"] in {"CONNECTING", "RECORDING"}
            count = data["fresh_seconds"]
            self.bar["value"] = count
            self.paused = data["entries_paused"]
            eligible = not data["entry_blocker"]
            self.hint.configure(text=data["entry_blocker"] or
                "Preview sends no orders. Confirm once to send one BUY and one SELL.",
                fg=MUTED if eligible else "#983714")
            if (data["last_status"] in {"OPEN", "REVIEW"} and not self.busy
                    and time.monotonic() >= self.next_sync):
                self.perform("sync")
            self.status.configure(text="XAUUSD   /   " + signal["status"])
            self.info.configure(text=f"Exness Zero demo    ·    Quote collection goal {duration(count)} / 24h"
                                + "    ·    " + data["last_status"])
            self.latest.configure(text=signal.get("reason") or
                f"Bid   {signal.get('bid','—')}     Ask   {signal.get('ask','—')}     "
                f"{signal.get('quality','')}     {signal.get('at','')[:19]}  UTC")
            mean = data["spread_mean"]
            values = [f"{data['quote_changes']:,}", f"{data['broker_ticks']:,}",
                      "—" if mean is None else f"${mean:.4f}", f"${float(data['net_usd']):.2f}"]
            for label, value in zip(self.values, values, strict=True):
                label.configure(text=value)
        except Exception as exc:
            self.info.configure(text=self.error(exc))
        self.buttons["pause"].configure(text="Resume entries" if self.paused else "Pause entries")
        for action, btn in self.buttons.items():
            blocked = self.busy or (running and action == "record")
            blocked |= (action == "demo" and not eligible) or (action == "stop" and not running)
            btn.configure(state="disabled" if blocked else "normal")
        self.window.after(2000, self.refresh)


def show(run, error):
    window = tk.Tk()
    Monitor(window, run, error)
    window.mainloop()
