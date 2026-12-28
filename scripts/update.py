"""Collect the newest Power Grid Bangladesh readings. Standard library only.

Reads the public hourly table, merges it into data/history.csv, and writes the
last seven days to site/readings.json for the page.
"""
import csv, json, os, re, ssl, subprocess, sys, tempfile, time, urllib.request
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
HISTORY, OUT = ROOT / "data/history.csv", ROOT / "site/readings.json"
SOURCE = "https://erp.powergrid.gov.bd/w/generations/view_generations?page={}"
WEATHER = ("https://api.open-meteo.com/v1/forecast?latitude=23.78&longitude=90.40"
           "&hourly=temperature_2m,shortwave_radiation&past_days=8&forecast_days=2&timezone=Asia%2FDhaka")
COLS = ["total", "gas", "oil", "coal", "hydro", "solar", "wind", "nuclear", "bheramara", "tripura", "adani", "nepal"]
HEAD = ["Date", "Time", "Generation(MW)", "Gas", "Liquid Fuel", "Coal", "Hydro", "Solar", "Wind", "Nuclear",
        "India", "Nepal", "Remarks", "Bheramara HVDC", "Tripura", "Adani"]
EPOCH = datetime(1970, 1, 1)
STALE_HOURS = 12      # fail the job (GitHub then emails you) only when data is older than this
MAX_PAGES = 6         # about ten days, enough to refill a gap


class Table(HTMLParser):
    def __init__(self):
        super().__init__()
        self.head, self.rows, self.row, self.cell = [], [], None, None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.row = []
        elif tag in ("td", "th"):
            self.cell = ""

    def handle_data(self, text):
        if self.cell is not None:
            self.cell += text

    def handle_endtag(self, tag):
        if self.cell is not None and tag in ("td", "th"):
            text = " ".join(self.cell.split())
            if tag == "th":
                self.head.append(text)
            elif self.row is not None:
                self.row.append(text)
            self.cell = None
        elif tag == "tr" and self.row:
            self.rows.append(self.row)
            self.row = None


def parse(html):
    """Return ({'2026-12-28T21:00': [12 ints]}, rejected rows). Raises if the columns changed."""
    t = Table()
    t.feed(html)
    if t.head[:len(HEAD)] != HEAD:
        raise ValueError(f"The table's columns changed: {t.head[:20]}")
    good, bad = {}, []
    for r in t.rows:
        try:
            when = datetime.strptime(r[0] + " " + r[1], "%d-%m-%Y %H:%M:%S")
            v = [int(float(x or 0)) for x in r[2:14]]
            if len(v) != 12 or v[0] <= 0 or min(v) < 0 or abs(v[0] - sum(v[1:])) > max(25, .01 * v[0]):
                raise ValueError("sources do not add up to the total")
            good[when.strftime("%Y-%m-%dT%H:%M")] = v
        except (ValueError, IndexError) as e:
            bad.append((r, str(e)))
    return good, bad


def openssl(*args, data=None):
    return subprocess.run(["openssl", *args], input=data, capture_output=True, check=True).stdout


def complete_chain(host, port=443):
    """The source's server leaves out its intermediate certificate. Browsers download it; do the same.

    Nothing is trusted blindly: the downloaded certificate must itself be signed by an authority
    this computer already trusts, and the server's certificate and name are then checked as usual.
    """
    leaf = ssl.get_server_certificate((host, port), timeout=30)     # read only to learn the issuer's address
    found = re.search(r"CA Issuers - URI:(http://\S+)", openssl("x509", "-noout", "-text", data=leaf.encode()).decode())
    if not found:
        raise ssl.SSLError("The server's certificate does not say where its issuer is")
    with urllib.request.urlopen(found[1], timeout=30) as r:
        raw = r.read()
    pem = raw if b"-----BEGIN" in raw else openssl("x509", "-inform", "DER", data=raw)
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "issuer.pem"
        path.write_bytes(pem)
        openssl("verify", str(path))                                # fails unless a trusted root signed it
        context = ssl.create_default_context()
        context.load_verify_locations(path)
    print("completed the certificate chain using", found[1])
    return context


CONTEXTS = {}


def get(url, tries=3):
    host = urlsplit(url).hostname
    for n in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "BidyutAtlas/1.0 (hourly public data map)"})
            with urllib.request.urlopen(req, timeout=60, context=CONTEXTS.get(host)) as r:
                return r.read().decode("utf-8", "replace")
        except OSError as e:
            print(f"try {n + 1}: {e}")
            if n == tries - 1:
                raise
            if "CERTIFICATE_VERIFY_FAILED" in str(e) and host not in CONTEXTS:
                try:
                    CONTEXTS[host] = complete_chain(host, urlsplit(url).port or 443)
                    continue
                except (OSError, subprocess.CalledProcessError) as e2:
                    print("could not complete the certificate chain:", getattr(e2, "stderr", None) or e2)
            time.sleep(10 * (n + 1))


def load():
    if not HISTORY.exists():
        return {}
    with HISTORY.open() as f:
        return {r["time"]: [int(r[c]) for c in COLS] for r in csv.DictReader(f)}


def hours(stamp):
    return (datetime.fromisoformat(stamp) - EPOCH).total_seconds() / 3600


def write(hist, weather, auto=True):
    HISTORY.parent.mkdir(exist_ok=True)
    with HISTORY.open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["time"] + COLS)
        w.writerows([k] + hist[k] for k in sorted(hist))
    last = max(map(hours, hist))
    rows = [[round(hours(k), 1)] + hist[k] for k in sorted(hist) if hours(k) >= last - 168]
    OUT.write_text(json.dumps({"auto": auto, "rows": rows, "weather": weather}, separators=(",", ":")))


def main():
    hist, before = load(), None
    before = dict(hist)
    old = json.loads(OUT.read_text()) if OUT.exists() else {}
    known = max(hist) if hist else ""
    try:
        for page in range(1, MAX_PAGES + 1):
            good, bad = parse(get(SOURCE.format(page)))
            for row, why in bad:
                print("skipped", row[:3], why)
            if not good:
                raise ValueError("No usable rows on the page")
            hist.update(good)
            if min(good) <= known:
                break
            time.sleep(3)
    except (OSError, ValueError) as e:
        print(f"::warning::Power Grid Bangladesh could not be read: {e}")
        now = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(hours=6)
        if not known or now - datetime.fromisoformat(known) > timedelta(hours=STALE_HOURS):
            sys.exit(f"No new readings since {known or 'ever'}")
        hist = before      # keep the last good data
    changed = hist != before or not old.get("auto")
    if changed:
        weather = old.get("weather")
        try:
            h = json.loads(get(WEATHER))["hourly"]
            weather = {"start": hours(h["time"][0]), "ghi": h["shortwave_radiation"], "temp": h["temperature_2m"]}
        except (OSError, ValueError, KeyError) as e:
            print(f"::warning::Weather not updated: {e}")
        write(hist, weather)
    print("newest reading", max(hist), "changed" if changed else "unchanged")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write(f"changed={'true' if changed else 'false'}\n")


if __name__ == "__main__":
    main()
