# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "toga",
# ]
# ///
"""Bank Tracker: balances, tiered interest and transfers across accounts.

Money is stored as whole cents (int). Rates are whole hundredths of a percent
(int): 4.25% is stored as 425. Typed input is parsed with the standard
library's decimal module.

Rates: each account has rate schedules. A schedule has an effective date and
one or more tiers. Tiers are marginal: each tier's rate applies only to the
part of the balance inside its band. Example, effective 1 Nov 2026:
6.00% on the first $250,000.00, then 5.00% up to $2,000,000.00
The last tier has no limit. Balance above the top tier's limit earns nothing.

Interest accrues daily at rate / 365 on each day's balance. It is not
compounded: it is paid on the 1st of the next month once you confirm it.
Each month is rounded to the cent once, half-up.

Back is the platform's own (the iOS ‹ in the bar, Android's Back) when
togax_jkingok is installed, as it is in MyPyStub; otherwise each screen has a
Back button.
"""

import datetime as dt
import hashlib
import json
import os
import ssl
import sys
import threading
import urllib.parse
import urllib.request
import uuid
from collections.abc import Callable
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import toga

back: Any = None  # togax_jkingok.back and .clipboard, if installed
clipboard: Any = None
try:
    from togax_jkingok import back, clipboard
except ImportError:  # not installed: Back buttons on screen, no copying
    pass

Account = dict[str, Any]
Store = dict[str, Any]

DAY_BASIS = 365
DATA_FILE = "bank_accounts.json"
ONE_DAY = dt.timedelta(days=1)
SPENT = "Spent / no account"

# Bank icons come from unavatar.io (free, no key). The bank's name is sent to
# that service. Anonymous use is rate limited, so icons are cached on the device
# and only fetched when a bank's name is first seen or the account is saved.
ICON_DIR = "bank_icons"
ICON_URL = "https://unavatar.io/apple-store/name:{name}"
USER_AGENT = "MyPyStub-BankTracker/1.0"
ICON_TYPES = {b"\x89PNG": ".png", b"\xff\xd8\xff": ".jpg"}
LABEL_WIDTH = 110


# ---------- money, rates and dates (plain Python, no Toga) ----------


def to_cents(text: str, label: str = "Amount") -> int:
    """Parse typed dollars ('1,234.56' or '$12') into whole cents."""
    try:
        value = Decimal(text.strip().replace(",", "").replace("$", ""))
    except InvalidOperation as err:
        raise ValueError(f"{label} must be a number") from err
    exponent = value.as_tuple().exponent
    if not value.is_finite() or not isinstance(exponent, int) or exponent < -2:
        raise ValueError(f"{label} can have at most 2 decimal places")
    return int(value * 100)


def to_rate_hundredths(text: str) -> int:
    """Parse a typed percentage ('4.25') into hundredths of a percent (425)."""
    try:
        value = Decimal(text.strip())
    except InvalidOperation as err:
        raise ValueError("Rate must be a number") from err
    if not value.is_finite() or value < 0:
        raise ValueError("Rate can't be negative")
    exponent = value.as_tuple().exponent
    if not isinstance(exponent, int) or exponent < -2:
        raise ValueError("Rate can have at most 2 decimal places")
    return int(value * 100)


def fmt_plain(cents: int) -> str:
    """Cents as text for editing, no $ or separators: 123456 -> '1234.56'."""
    sign = "-" if cents < 0 else ""
    whole, part = divmod(abs(cents), 100)
    return f"{sign}{whole}.{part:02d}"


def dollars(cents: int) -> str:
    """Cents as a dollar label: 123456 -> '$1,234.56', -5 -> '-$0.05'."""
    sign = "-" if cents < 0 else ""
    whole, part = divmod(abs(cents), 100)
    return f"{sign}${whole:,}.{part:02d}"


def dollars_signed(cents: int) -> str:
    """Like dollars() but always shows + or - for transactions."""
    return "+" + dollars(cents) if cents > 0 else dollars(cents)


def rate_text(hundredths: int) -> str:
    """Hundredths of a percent as text: 425 -> '4.25%'."""
    return f"{hundredths // 100}.{hundredths % 100:02d}%"


def limit_text(cents: int | None) -> str:
    """A tier's upper limit as text."""
    return "no limit" if cents is None else f"up to {dollars(cents)}"


def round_cents(amount: Fraction) -> int:
    """Round an exact Fraction of cents to whole cents, half away from zero."""
    sign = -1 if amount < 0 else 1
    return sign * int(abs(amount) + Fraction(1, 2))


def long_date(day: dt.date) -> str:
    """A date as '1 Nov 2026'."""
    return f"{day.day} {day:%b %Y}"


def month_start(day: dt.date) -> dt.date:
    """The 1st of the day's month."""
    return day.replace(day=1)


def next_month(day: dt.date) -> dt.date:
    """The 1st of the month after the day's."""
    first = month_start(day)
    if first.month == 12:
        return dt.date(first.year + 1, 1, 1)
    return dt.date(first.year, first.month + 1, 1)


def month_key(day: dt.date) -> str:
    """The day's month as 'YYYY-MM'."""
    return f"{day.year:04d}-{day.month:02d}"


def account_opening(acct: Account) -> dt.date:
    """The day the account was opened."""
    return dt.date.fromisoformat(acct["opening_date"])


def txn_day(txn: dict[str, Any]) -> dt.date:
    """The day of a transaction."""
    return dt.date.fromisoformat(txn["date"])


def validate_tiers(tiers: list[dict[str, Any]]) -> None:
    """Raise ValueError unless the tiers form a valid ladder.

    A ladder that ends with a limit is allowed: balance above it earns nothing.
    """
    if not tiers:
        raise ValueError("Add at least one rate tier")
    previous = 0
    for index, tier in enumerate(tiers):
        limit = tier["up_to"]
        if limit is None and index != len(tiers) - 1:
            raise ValueError("Only the last tier can have no limit")
        if limit is not None:
            if limit <= previous:
                raise ValueError("Each tier's limit must be above the one before")
            previous = limit


def tiers_on(acct: Account, day: dt.date) -> list[dict[str, Any]]:
    """Tiers in force on a day. Before the first effective date, the earliest."""
    groups = sorted(acct["rates"], key=lambda g: g["from"])
    if not groups:
        return []
    current = groups[0]["tiers"]
    for group in groups:
        if dt.date.fromisoformat(group["from"]) > day:
            break
        current = group["tiers"]
    return current


def balance_on(acct: Account, day: dt.date) -> int:
    """Balance in cents at the end of a day."""
    if day < account_opening(acct):
        return 0
    return acct["opening_balance"] + sum(
        t["amount"] for t in acct["transactions"] if txn_day(t) <= day
    )


def tiered_numerator(balance: int, tiers: list[dict[str, Any]]) -> int:
    """Balance (cents) x rate (hundredths), summed over tier bands.

    Divide by 10000 for the annual interest in cents. Negative balances earn
    nothing.
    """
    if balance <= 0:
        return 0
    total = 0
    lower = 0
    for tier in tiers:
        upper = tier["up_to"]
        top = balance if upper is None else min(balance, upper)
        if top > lower:
            total += (top - lower) * tier["rate"]
        if upper is None or balance <= upper:
            break
        lower = upper
    return total


def accrual(acct: Account, start: dt.date, end: dt.date) -> Fraction:
    """Exact interest in cents from start (inclusive) to end (exclusive).

    Each day: balance tiers x rate / 10000 / 365. Kept as an exact Fraction
    and rounded once by the caller, so no daily rounding drift.
    """
    total = Fraction(0)
    day = max(start, account_opening(acct))
    while day < end:
        numerator = tiered_numerator(balance_on(acct, day), tiers_on(acct, day))
        total += Fraction(numerator, 10000 * DAY_BASIS)
        day += ONE_DAY
    return total


def predicted_month_cents(acct: Account, today: dt.date) -> int:
    """All of this month's interest, from today's balance and the rates."""
    return round_cents(accrual(acct, month_start(today), next_month(today)))


def predicted_on_first_cents(acct: Account, today: dt.date) -> int:
    """The balance expected on the 1st, once this month's interest is paid."""
    return balance_on(acct, today) + predicted_month_cents(acct, today)


def daily_interest_cents(acct: Account, day: dt.date) -> int:
    """Interest for one day on that day's balance, in cents (rounded)."""
    numerator = tiered_numerator(balance_on(acct, day), tiers_on(acct, day))
    return round_cents(Fraction(numerator, 10000 * DAY_BASIS))


def unpaid_interest(acct: Account, today: dt.date) -> list[dict[str, Any]]:
    """Past months whose interest has not been confirmed as paid."""
    paid = {
        t.get("interest_month") for t in acct["transactions"] if t["kind"] == "interest"
    }
    owed = []
    month = month_start(account_opening(acct))
    while month < month_start(today):
        key = month_key(month)
        if key not in paid:
            amount = round_cents(accrual(acct, month, next_month(month)))
            if amount > 0:
                owed.append(
                    {"month": key, "amount": amount, "pay_date": next_month(month)}
                )
        month = next_month(month)
    return owed


def deposit_status(acct: Account, today: dt.date) -> SimpleNamespace | None:
    """None if no minimum applies, else this month's deposits against it."""
    if not acct.get("min_deposit_required"):
        return None
    key = month_key(today)
    total = sum(
        t["amount"]
        for t in acct["transactions"]
        if t["kind"] == "txn" and t["amount"] > 0 and t["date"][:7] == key
    )
    need = acct.get("min_deposit", 0)
    return SimpleNamespace(total=total, need=need, ok=total >= need)


def make_ssl_context() -> ssl.SSLContext:
    """An SSL context, with certifi's certificates where it's installed."""
    try:
        import certifi
    except ImportError:
        return ssl.create_default_context()
    return ssl.create_default_context(cafile=certifi.where())


def icon_base(data_dir: Path, bank: str) -> Path:
    """Cache path without extension, from a hash of the bank's name.

    Case and extra spaces are ignored, so 'Commonwealth Bank' and
    'commonwealth  bank' share one icon.
    """
    key = " ".join(bank.split()).casefold()
    digest = hashlib.sha256(key.encode("utf-8")).hexdigest()[:32]
    return data_dir / ICON_DIR / digest


def find_icon(data_dir: Path, bank: str) -> Path | None:
    """The cached icon, as PNG, or None.

    toga.Icon doesn't take JPEG, so a cached JPEG is converted to PNG with
    toga.Image. Call it on the main thread only, which UIKit needs.
    """
    base = icon_base(data_dir, bank)
    png, jpg = base.with_suffix(".png"), base.with_suffix(".jpg")
    if png.exists():
        return png
    if not jpg.exists():
        return None
    try:
        toga.Image(src=jpg).save(png)
    except Exception:  # noqa: BLE001  # keep the JPEG; the detail picture works
        return jpg
    jpg.unlink(missing_ok=True)
    return png


def fetch_icon(data_dir: Path, bank: str) -> Path | None:
    """Download a bank's icon and cache it. The path, or None if none was found.

    fallback=false makes unavatar return 404 when it has no icon, so a generic
    picture is never cached. Errors (rate limits too) raise, and the caller
    keeps any icon it has.
    """
    name = urllib.parse.quote(bank, safe="")
    url = ICON_URL.format(name=name) + "?fallback=false"
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    context = make_ssl_context()
    with urllib.request.urlopen(request, timeout=15, context=context) as response:
        data = response.read(2_000_000)
    ext = next((e for magic, e in ICON_TYPES.items() if data.startswith(magic)), None)
    if ext is None:
        return None
    base = icon_base(data_dir, bank)
    for old in (".png", ".jpg"):
        base.with_suffix(old).unlink(missing_ok=True)
    path = base.with_suffix(ext)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


# ---------- storage and changes to it ----------


def load_store(path: Path) -> Store:
    """The saved accounts, or an empty store."""
    if not path.exists():
        return {"version": 3, "accounts": []}
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def save_store(path: Path, store: Store) -> None:
    """Save atomically: a crash never leaves a half-written file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    with temp.open("w", encoding="utf-8") as handle:
        json.dump(store, handle, indent=2)
    os.replace(temp, path)


def find_account(store: Store, acct_id: str) -> Account:
    """The account with this id."""
    for acct in store["accounts"]:
        if acct["id"] == acct_id:
            return acct
    raise KeyError("account not found")


def make_entry(
    day: dt.date,
    amount: int,
    counterpart: str | None,
    note: str,
    kind: str,
    pair: str | None = None,
    interest_month: str | None = None,
) -> dict[str, Any]:
    """A new transaction record."""
    return {
        "id": uuid.uuid4().hex,
        "date": day.isoformat(),
        "amount": amount,
        "kind": kind,
        "counterpart": counterpart,
        "pair": pair,
        "note": note,
        "interest_month": interest_month,
    }


def add_entry(
    store: Store,
    acct_id: str,
    day: dt.date,
    amount: int,
    counterpart_id: str | None = None,
    note: str = "",
    kind: str = "txn",
    interest_month: str | None = None,
) -> None:
    """Add a transaction, and its mirror on the other account of a transfer."""
    acct = find_account(store, acct_id)
    if day < account_opening(acct):
        opened = long_date(account_opening(acct))
        raise ValueError(f"Date is before this account was opened ({opened})")
    pair = None
    if counterpart_id:
        if counterpart_id == acct_id:
            raise ValueError("An account can't transfer to itself")
        other = find_account(store, counterpart_id)
        if day < account_opening(other):
            raise ValueError(f"Date is before {other['name']} was opened")
        pair = uuid.uuid4().hex
        other["transactions"].append(
            make_entry(day, -amount, acct_id, note, kind, pair)
        )
    acct["transactions"].append(
        make_entry(day, amount, counterpart_id, note, kind, pair, interest_month)
    )


def delete_account(store: Store, acct_id: str) -> None:
    """Delete an account, and its transfers from the other accounts."""
    for other in store["accounts"]:
        other["transactions"] = [
            t for t in other["transactions"] if t.get("counterpart") != acct_id
        ]
    store["accounts"] = [a for a in store["accounts"] if a["id"] != acct_id]


def set_balance_to(store: Store, acct_id: str, today: dt.date, target: int) -> None:
    """Add an adjustment today so the balance is `target` cents."""
    diff = target - balance_on(find_account(store, acct_id), today)
    if diff:
        add_entry(
            store, acct_id, today, diff, note="Balance adjustment", kind="adjustment"
        )


def transaction_notices(
    signed: int, here: str, there: str | None, names: dict[str, str]
) -> list[str]:
    """Lines to show after saving a transaction.

    `signed` is the amount on `here`; `there` is the other account's id for a
    transfer, or None. `names` maps account id to label.
    """
    if there is None:
        if signed > 0:
            return [f"Deposited {dollars(signed)} into {names[here]}"]
        return [f"Withdrew {dollars(-signed)} from {names[here]}"]
    amount = dollars(abs(signed))
    source, dest = (here, there) if signed < 0 else (there, here)
    return [
        f"Withdrew {amount} from {names[source]}",
        f"Deposited {amount} into {names[dest]}",
    ]


# ---------- the app (Toga UI) ----------


def label(text: str, **style: Any) -> toga.Label:
    """A label with Pack style keywords."""
    return toga.Label(text, **style)


def row(text: str, widget: toga.Widget, money: bool = False) -> toga.Box:
    """A form row: a label, a $ sign for money, then the input."""
    children: list[toga.Widget] = [label(text, width=LABEL_WIDTH)]
    if money:
        children.append(label("$", margin_right=2))
    return toga.Row(children=[*children, widget], margin=3)


def button(text: str, on_press: Any, **style: Any) -> toga.Button:
    """A button that fills its share of a row."""
    return toga.Button(text, on_press=on_press, **{"flex": 1, "margin": 3, **style})


class BankTracker:
    """The tracker's screens, shown in the main window over whatever was there."""

    def __init__(self, app: toga.App, data_dir: Path) -> None:
        self.app = app
        window = app.main_window
        assert isinstance(window, toga.MainWindow)
        self.window = window
        self.data_dir = data_dir
        self.path = data_dir / DATA_FILE
        self.store = load_store(self.path)
        # MyPyStub's stack of screens: it gets ours until Back leaves the tracker.
        # Decided before building, so the first screen knows if Back can leave.
        self.stack: list[Any] | None = getattr(window, "content_stack", None)
        self.platform_back = back is not None and back.system_back()
        self.remove_handler: Callable[[], None] | None = None
        self.screen: toga.Widget | None = None  # what we're showing now
        self.view: str | None = None
        self.up: Callable[[], None] | None = None  # where Back goes from here
        self.redraw: Callable[[], None] = lambda: None
        self.checked_month: str | None = None
        self.icon_busy: set[str] = set()  # banks with a download running
        self.icon_tried: set[str] = set()  # tried this session: don't repeat

    # -- showing screens, and Back --

    def present(
        self,
        view: str,
        title: str,
        children: list[toga.Widget],
        up: Callable[[], None] | None,
        redraw: Callable[[], None],
        scroll: bool = False,
        own_back: bool = True,
    ) -> None:
        """Show a built screen. `up` is where Back goes; None leaves the tracker.

        On desktops (or without togax_jkingok) the screen ends with its own
        Back button, unless `own_back` is False (a form's Cancel does it); on
        iOS and Android, Back is the platform's.
        """
        leave = up or self.leave
        has_back = up is not None or self.stack is not None
        if own_back and has_back and not self.platform_back:
            children = [*children, toga.Button("‹ Back", on_press=lambda w: leave())]
        column = toga.Column(children=children, margin=10, flex=0 if scroll else 1)
        screen = toga.ScrollContainer(content=column, flex=1) if scroll else column
        first = self.screen is None
        if first and self.stack is not None:
            # Pushed once the first screen is built: a failed build changes nothing
            self.stack.append((self.window.title, self.window.content))
        self.screen, self.view, self.up, self.redraw = screen, view, up, redraw
        self.window.title = title
        self.window.content = screen
        if first and back is not None and self.platform_back:
            # Ours is asked first while the tracker shows (it stacks on others)
            self.remove_handler = back.add_handler(
                self.app, self.can_go_back, self.go_back
            )
        if back is not None:
            back.update()

    def showing(self) -> bool:
        """Whether one of the tracker's screens is the one showing."""
        return self.screen is not None and self.window.content is self.screen

    def can_go_back(self) -> bool:
        """Whether Back has somewhere to go from the screen showing."""
        return self.showing() and (self.up is not None or self.stack is not None)

    def go_back(self) -> bool:
        """Back: up a screen, or out of the tracker from the first one."""
        if not self.can_go_back():
            return False
        (self.up or self.leave)()
        return True

    def leave(self) -> None:
        """Give the screen back to what was there before (MyPyStub's list)."""
        if self.stack:
            self.window.title, self.window.content = self.stack.pop()
        self.view = None
        if self.remove_handler is not None:
            self.remove_handler()  # Back is the launcher's again
            self.remove_handler = None
        if back is not None:
            back.update()

    def save(self) -> None:
        """Write the store to the data file."""
        save_store(self.path, self.store)

    def accounts(self) -> list[Account]:
        """All accounts."""
        return self.store["accounts"]

    def copy(self, text: str, status: toga.Label) -> None:
        """Copy text to the clipboard, and say so."""
        if clipboard is not None and clipboard.write_text(text):
            status.text = f"Copied {text}"
        else:
            status.text = f"Can't copy here. Select {text} to copy it."

    def icon_for(self, acct: Account) -> Path | None:
        """The bank's cached icon; starts a download the first time it's missing."""
        bank = acct["bank"]
        path = find_icon(self.data_dir, bank)
        if path is None and bank not in self.icon_tried:
            self.refresh_icon(bank)
        return path

    def refresh_icon(self, bank: str) -> None:
        """Download the bank's icon in the background, then redraw the screen.

        Does nothing if the icon is already cached or a download is running.
        """
        if bank in self.icon_busy or find_icon(self.data_dir, bank) is not None:
            return
        self.icon_busy.add(bank)
        self.icon_tried.add(bank)

        def worker() -> None:
            try:
                fetch_icon(self.data_dir, bank)
            except Exception:  # noqa: BLE001, S110  # offline, rate limit, no icon
                pass
            finally:
                self.app.loop.call_soon_threadsafe(self.icon_done, bank)

        threading.Thread(target=worker, daemon=True).start()

    def icon_done(self, bank: str) -> None:
        """A download finished: redraw a screen that shows icons."""
        self.icon_busy.discard(bank)
        if self.showing() and self.view in ("list", "detail"):
            self.redraw()

    # -- welcome screen --

    def show_welcome(self) -> None:
        """First screen: headline figures, then Transaction and Accounts."""
        today = dt.date.today()
        accounts = self.accounts()
        count = len(accounts)
        days = (next_month(today) - today).days

        def big(text: str, size: int, **style: Any) -> toga.Label:
            return label(text, font_size=size, text_align="center", **style)

        net_worth = sum(balance_on(a, today) for a in accounts)
        daily = sum(daily_interest_cents(a, today) for a in accounts)
        monthly = sum(predicted_month_cents(a, today) for a in accounts)
        self.present(
            "welcome",
            "Bank Tracker",
            [
                big("Net Worth", 18, margin_top=20),
                big(dollars(net_worth), 40, font_weight="bold"),
                big(
                    f"in {count} account{'s' if count != 1 else ''}",
                    18,
                    margin_bottom=20,
                ),
                big("Estimated Daily Interest", 18),
                big(dollars(daily), 30, font_weight="bold", margin_bottom=14),
                big("Estimated Monthly Interest", 18),
                big(dollars(monthly), 30, font_weight="bold", margin_bottom=14),
                big(f"{days} day{'s' if days != 1 else ''} to pay day", 18),
                toga.Box(flex=1),
                toga.Row(
                    children=[
                        button("➕ Transaction", lambda w: self.show_transaction(None)),
                        button("Accounts", lambda w: self.show_list()),
                    ]
                ),
            ],
            up=None,
            redraw=self.show_welcome,
        )
        self.start_rollover_check(today)

    # -- list screen --

    def show_list(self) -> None:
        """All accounts, with their balances and predicted interest."""
        today = dt.date.today()
        accounts = self.accounts()
        rows = []
        for acct in accounts:
            icon_path = self.icon_for(acct)
            balance = dollars(balance_on(acct, today))
            lines = [f"💰 {balance} · 📈 {dollars(predicted_month_cents(acct, today))}"]
            if acct.get("bsb") or acct.get("number"):
                lines.append(
                    f"🔢 {acct.get('bsb') or '-'} · {acct.get('number') or '-'}"
                )
            status = deposit_status(acct, today)
            if status and not status.ok:
                lines.append("⚠️ Minimum deposit missing")
            rows.append(
                {
                    "id": acct["id"],
                    "title": f"🏦 {acct['bank']} · {acct['name']}",
                    "subtitle": "\n".join(lines),
                    "icon": toga.Icon(icon_path) if icon_path else None,
                }
            )

        def on_delete(widget: toga.DetailedList, row: Any, **kwargs: Any) -> None:
            self.app.loop.create_task(self.confirm_delete(row.id))

        def on_edit(widget: toga.DetailedList, row: Any, **kwargs: Any) -> None:
            self.show_edit(row.id)

        listing: toga.Widget = toga.DetailedList(
            data=rows,
            on_select=lambda w: w.selection and self.show_detail(w.selection.id),
            primary_action="Delete",
            on_primary_action=on_delete,
            secondary_action="Edit",
            on_secondary_action=on_edit,
            flex=1,
        )
        if not rows:
            listing = label("No accounts yet. Tap ➕ to add one.", margin=10, flex=1)

        net_worth = sum(balance_on(a, today) for a in accounts)
        predicted = sum(predicted_month_cents(a, today) for a in accounts)
        self.present(
            "list",
            "Accounts",
            [
                label(f"💰 Net worth {dollars(net_worth)}", font_weight="bold"),
                label(f"📈 Interest predicted {dollars(predicted)}", margin=(4, 0, 6)),
                listing,
                button("➕ Add account", lambda w: self.show_edit(None), flex=0),
            ],
            up=self.show_welcome,
            redraw=self.show_list,
        )
        self.start_rollover_check(today)

    def start_rollover_check(self, today: dt.date) -> None:
        """Once a month, ask about unpaid interest from past months."""
        if self.checked_month != month_key(today):
            self.checked_month = month_key(today)
            self.app.loop.create_task(self.check_rollover())

    async def check_rollover(self) -> None:
        """Confirm each past month's interest as paid, one dialog at a time."""
        today = dt.date.today()
        for acct in list(self.accounts()):
            for owed in unpaid_interest(acct, today):
                ok = await self.window.dialog(
                    toga.ConfirmDialog(
                        "Confirm interest",
                        f"{acct['bank']} · {acct['name']}\n"
                        f"Deposit {dollars(owed['amount'])} interest for "
                        f"{owed['month']} on {long_date(owed['pay_date'])}?",
                    )
                )
                if ok:
                    add_entry(
                        self.store,
                        acct["id"],
                        owed["pay_date"],
                        owed["amount"],
                        note=f"Interest {owed['month']}",
                        kind="interest",
                        interest_month=owed["month"],
                    )
                    self.save()
        if self.showing() and self.view in ("welcome", "list"):
            self.redraw()

    # -- detail screen --

    def show_detail(self, acct_id: str) -> None:
        """One account: contact numbers to copy, figures and recent history."""
        acct = find_account(self.store, acct_id)
        today = dt.date.today()
        status_label = label("", margin_top=4)

        icon_path = self.icon_for(acct)
        picture = []
        if icon_path:
            image = toga.Image(src=icon_path)
            picture = [toga.ImageView(image, width=64, height=64, margin_bottom=4)]

        contact = [
            toga.Button(
                f"🔢 {name} {acct[key]}  📋",
                on_press=lambda w, v=acct[key]: self.copy(v, status_label),
                margin=3,
            )
            for key, name in (("bsb", "BSB"), ("number", "Account"))
            if acct.get(key)
        ]

        status = deposit_status(acct, today)
        warning = ""
        if status and not status.ok:
            warning = f"⚠️ Min deposit {dollars(status.total)} of {dollars(status.need)}"

        recent = sorted(acct["transactions"], key=lambda t: t["date"], reverse=True)
        history = (
            "\n".join(
                f"{t['date']}  {dollars_signed(t['amount'])}  {t['note'] or t['kind']}"
                for t in recent[:8]
            )
            or "No transactions yet."
        )
        on_first = dollars(predicted_on_first_cents(acct, today))

        self.present(
            "detail",
            acct["name"],
            [
                *picture,
                label(f"🏦 {acct['bank']}", font_weight="bold"),
                label(acct["name"], margin_bottom=6),
                *contact,
                label(f"💰 Balance {dollars(balance_on(acct, today))}", margin_top=8),
                label(
                    "📈 Interest predicted "
                    f"{dollars(predicted_month_cents(acct, today))}"
                ),
                label(f"🔮 On {long_date(next_month(today))} {on_first}"),
                label(warning, margin_top=4),
                status_label,
                toga.MultilineTextInput(value=history, readonly=True, flex=1),
                toga.Row(
                    children=[
                        button(
                            "➕ Transaction", lambda w: self.show_transaction(acct_id)
                        ),
                        button("✏️ Edit", lambda w: self.show_edit(acct_id)),
                        button(
                            "🗑 Delete",
                            lambda w: self.app.loop.create_task(
                                self.confirm_delete(acct_id)
                            ),
                        ),
                    ]
                ),
            ],
            up=self.show_list,
            redraw=lambda: self.show_detail(acct_id),
        )

    async def confirm_delete(self, acct_id: str) -> None:
        """Every delete (swipe and button) goes through this confirmation."""
        acct = find_account(self.store, acct_id)
        ok = await self.window.dialog(
            toga.ConfirmDialog(
                "Delete account?",
                f"Delete {acct['bank']} · {acct['name']} and its transactions? "
                "Transfers to other accounts are removed from them too.",
            )
        )
        if ok:
            delete_account(self.store, acct_id)
            self.save()
            self.show_list()

    # -- transaction screen --

    def show_transaction(self, acct_id: str | None) -> None:
        """Add a transaction to an account, or (None) to one chosen here."""
        today = dt.date.today()
        manual = acct_id is None

        def up() -> None:
            self.show_detail(acct_id) if acct_id else self.show_welcome()

        labels = {f"{o['bank']} · {o['name']}": o["id"] for o in self.accounts()}
        if manual and not labels:
            self.present(
                "transaction",
                "Transaction",
                [label("Add an account first.")],
                up=up,
                redraw=up,
            )
            return

        from_pick = toga.Selection(items=list(labels), flex=1)
        kind = toga.Selection(items=["Deposit", "Withdrawal"], flex=1)
        amount = toga.TextInput(placeholder="0.00", flex=1)
        day = toga.DateInput(value=today, flex=1)
        note = toga.TextInput(placeholder="Optional", flex=1)
        others = {n: oid for n, oid in labels.items() if manual or oid != acct_id}
        other = toga.Selection(items=[SPENT, *others], flex=1)
        message = label("", margin_top=4)

        async def save_transaction(widget: toga.Widget) -> None:
            try:
                target = acct_id or labels[str(from_pick.value)]
                cents = to_cents(amount.value, "Amount")
                if cents <= 0:
                    raise ValueError("Amount must be more than zero")
                signed = cents if kind.value == "Deposit" else -cents
                counterpart = None if other.value == SPENT else others[str(other.value)]
                add_entry(
                    self.store,
                    target,
                    day.value,
                    signed,
                    counterpart,
                    note.value.strip(),
                )
            except (ValueError, KeyError) as err:
                message.text = str(err)
                return
            self.save()
            names = {oid: name for name, oid in labels.items()}
            for text in transaction_notices(signed, target, counterpart, names):
                await self.window.dialog(toga.InfoDialog("Transaction saved", text))
            up()

        if manual:
            heading, first = "➕ Transaction", [row("From", from_pick)]
        else:
            acct = find_account(self.store, acct_id)
            heading, first = f"➕ {acct['bank']} · {acct['name']}", []
        self.present(
            "transaction",
            "Transaction",
            [
                label(heading, font_weight="bold", margin_bottom=8),
                *first,
                row("Type", kind),
                row("Amount", amount, money=True),
                row("Date", day),
                row("Account", other),
                row("Note", note),
                message,
                toga.Button("💾 Save", on_press=save_transaction, margin_top=8),
                toga.Button("Cancel", on_press=lambda w: up(), margin_top=4),
            ],
            up=up,
            redraw=lambda: self.show_transaction(acct_id),
            own_back=False,
        )

    # -- edit / add screen --

    def show_edit(self, acct_id: str | None) -> None:
        """Edit an account, or (None) add one, with its rate schedule."""
        acct = find_account(self.store, acct_id) if acct_id else None
        up = (lambda: self.show_detail(acct_id)) if acct_id else self.show_list
        today = dt.date.today()
        schedule = [
            {"from": g["from"], "tiers": [dict(t) for t in g["tiers"]]}
            for g in (acct["rates"] if acct else [])
        ]
        tiers: list[dict[str, Any]] = []  # building, for the next effective date

        def text_in(value: str, placeholder: str) -> toga.TextInput:
            return toga.TextInput(value=value, placeholder=placeholder, flex=1)

        bank = text_in(acct["bank"] if acct else "", "Required")
        name = text_in(acct["name"] if acct else "", "Required")
        bsb = text_in(acct.get("bsb", "") if acct else "", "Optional")
        number = text_in(acct.get("number", "") if acct else "", "Optional")
        current = text_in(fmt_plain(balance_on(acct, today)) if acct else "", "0.00")
        start = text_in("", "0.00")
        if acct:
            start.enabled = False  # the opening balance is fixed once it exists
            start.placeholder = "Opened " + long_date(account_opening(acct))
        min_switch = toga.Switch(
            "Minimum monthly deposit",
            value=bool(acct and acct.get("min_deposit_required")),
        )
        min_amount = text_in(
            fmt_plain(acct.get("min_deposit", 0)) if acct else "", "0.00"
        )
        tier_limit = text_in("", "Blank = no limit")
        tier_rate = text_in("", "e.g. 4.25")
        effective = toga.DateInput(value=today, flex=1)
        message = label("", margin_top=4)

        def tier_rows() -> list[dict[str, str]]:
            return [
                {
                    "title": limit_text(t["up_to"]),
                    "subtitle": f"{rate_text(t['rate'])} pa",
                }
                for t in tiers
            ]

        def schedule_rows() -> list[dict[str, Any]]:
            schedule.sort(key=lambda g: g["from"])
            return [
                {
                    "title": f"From {long_date(dt.date.fromisoformat(g['from']))}",
                    "subtitle": "; ".join(
                        f"{rate_text(t['rate'])} {limit_text(t['up_to'])}"
                        for t in g["tiers"]
                    ),
                }
                for g in schedule
            ]

        tier_list = toga.DetailedList(data=tier_rows(), height=110)
        schedule_list = toga.DetailedList(data=schedule_rows(), height=110)

        def selected(listing: toga.DetailedList) -> int | None:
            """The index of the selected row, or None."""
            pick = listing.selection
            return None if pick is None else listing.data.index(pick)

        def add_tier(widget: toga.Widget) -> None:
            try:
                limit = None
                if tier_limit.value.strip():
                    limit = to_cents(tier_limit.value, "Tier limit")
                candidate = [
                    *tiers,
                    {"up_to": limit, "rate": to_rate_hundredths(tier_rate.value)},
                ]
                validate_tiers(candidate)
            except ValueError as err:
                message.text = str(err)
                return
            tiers[:] = candidate
            tier_list.data = tier_rows()
            tier_limit.value = tier_rate.value = message.text = ""

        def remove_tier(widget: toga.Widget) -> None:
            index = selected(tier_list)
            if index is None:
                message.text = "Select a tier first"
                return
            del tiers[index]
            tier_list.data = tier_rows()

        def add_schedule(widget: toga.Widget) -> None:
            day_value = effective.value.isoformat()
            try:
                validate_tiers(tiers)
                if any(g["from"] == day_value for g in schedule):
                    raise ValueError(
                        f"There is already a rate from {long_date(effective.value)}"
                    )
            except ValueError as err:
                message.text = str(err)
                return
            schedule.append({"from": day_value, "tiers": [dict(t) for t in tiers]})
            tiers.clear()
            tier_list.data = tier_rows()
            schedule_list.data = schedule_rows()
            message.text = ""

        def remove_schedule(widget: toga.Widget) -> None:
            index = selected(schedule_list)
            if index is None:
                message.text = "Select a rate date first"
                return
            del schedule[index]
            schedule_list.data = schedule_rows()

        def save_edit(widget: toga.Widget) -> None:
            nonlocal acct
            previous_bank = acct["bank"] if acct else None
            try:
                bank_value, name_value = bank.value.strip(), name.value.strip()
                if not bank_value or not name_value:
                    raise ValueError("Bank and account name are required")
                key = (bank_value, name_value)
                if any(
                    o["id"] != acct_id and (o["bank"], o["name"]) == key
                    for o in self.accounts()
                ):
                    raise ValueError("There's already an account with that name")
                target = to_cents(current.value, "Current balance")
                minimum = 0
                if min_switch.value:
                    minimum = to_cents(min_amount.value, "Minimum deposit")
                    if minimum <= 0:
                        raise ValueError("Minimum deposit must be more than zero")
                opening = 0
                if acct is None:
                    if not start.value.strip():
                        raise ValueError("Enter the balance at the start of this month")
                    opening = to_cents(start.value, "Start-of-month balance")
                for group in schedule:
                    validate_tiers(group["tiers"])
            except ValueError as err:
                message.text = str(err)
                return

            if acct is None:
                acct = {
                    "id": uuid.uuid4().hex,
                    "opening_date": month_start(today).isoformat(),
                    "opening_balance": opening,
                    "transactions": [],
                }
                self.accounts().append(acct)
            acct.update(
                {
                    "bank": bank_value,
                    "name": name_value,
                    "bsb": bsb.value.strip(),
                    "number": number.value.strip(),
                    "rates": schedule,
                    "min_deposit_required": bool(min_switch.value),
                    "min_deposit": minimum,
                }
            )
            set_balance_to(self.store, acct["id"], today, target)
            self.save()
            # Fetch the icon again only when the bank's name changed (or it's
            # new). The old icon stays, in case another account uses that bank.
            if previous_bank != acct["bank"]:
                self.icon_tried.discard(acct["bank"])
                self.refresh_icon(acct["bank"])
            self.show_detail(acct["id"])

        def bold(text: str) -> toga.Label:
            return label(text, font_weight="bold", margin_top=8)

        self.present(
            "edit",
            "Account" if acct else "New account",
            [
                label(
                    "✏️ Account" if acct else "➕ New account",
                    font_weight="bold",
                    margin_bottom=6,
                ),
                row("Bank", bank),
                row("Account name", name),
                row("BSB", bsb),
                row("Account no.", number),
                row("Current", current, money=True),
                row("Start of month", start, money=True),
                toga.Row(children=[min_switch], margin=3),
                row("Minimum", min_amount, money=True),
                bold("📅 Rate tiers for the next date"),
                tier_list,
                row("Up to $", tier_limit),
                row("Rate %", tier_rate),
                toga.Row(
                    children=[
                        button("➕ Add tier", add_tier),
                        button("🗑 Remove tier", remove_tier),
                    ]
                ),
                row("Effective", effective),
                toga.Button(
                    "➕ Add rate from this date", on_press=add_schedule, margin=3
                ),
                bold("📅 Rate history"),
                schedule_list,
                toga.Button(
                    "🗑 Remove selected date", on_press=remove_schedule, margin=3
                ),
                message,
                toga.Button("💾 Save", on_press=save_edit, margin_top=8),
                toga.Button("Cancel", on_press=lambda w: up(), margin_top=4),
            ],
            up=up,
            redraw=lambda: self.show_edit(acct_id),
            scroll=True,
            own_back=False,
        )


# ---------- starting it ----------


def build(app: toga.App) -> None:
    """Show the tracker's first screen. Runs on the app's main thread.

    Everything it writes is in one folder of its own:
    <app data>/BankTracker/bank_accounts.json and .../bank_icons/<hash>.png
    """
    data_dir = Path(app.paths.data) / "BankTracker"
    (data_dir / ICON_DIR).mkdir(parents=True, exist_ok=True)
    BankTracker(app, data_dir).show_welcome()


class Standalone(toga.App):
    """The app, when the script runs on its own (`uv run` on a computer)."""

    def startup(self) -> None:
        """Make the window and show the tracker."""
        self.main_window = toga.MainWindow()
        build(self)


def main() -> None:
    """Show the tracker: over MyPyStub's screen, or as an app of its own."""
    app = toga.App.app
    if app is not None:
        # Inside MyPyStub: change the screen on the main thread, and return
        app.loop.call_soon_threadsafe(build, app)
    else:
        if back is not None and sys.platform == "android":
            back.prepare()  # Android's Back needs it before the app is made
        Standalone("Bank Tracker", "com.example.banktracker").main_loop()


if __name__ == "__main__":
    main()
