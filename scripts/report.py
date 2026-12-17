#!/usr/bin/env python3
"""Google Search Console + Bing Webmaster Tools report for every site you own.

Pulls clicks and impressions for all your Search Console properties and Bing
Webmaster sites, merges www / non-www / domain properties, and writes one Excel
workbook: last 28 days vs the 28 days before, last 3 months vs the 3 before.

Usage
  python3 scripts/report.py --demo                # fake data, no accounts needed
  python3 scripts/report.py                       # real report
  python3 scripts/report.py --check-expired       # also list domains that no longer resolve
  python3 scripts/report.py --remove-expired      # ...and remove them from GSC + Bing (asks first)

Setup: see README.md (one-time Google sign-in with scripts/google_auth.py,
Bing API key in the BING_API_KEY environment variable).
"""
import argparse, json, os, random, re, subprocess, sys, time
import urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

HOME = os.path.expanduser("~")
CONF_DIR = os.path.join(HOME, ".config", "search-console-bing-report")
DEFAULT_TOKEN = os.path.join(CONF_DIR, "google_token.json")
GSC = "https://www.googleapis.com/webmasters/v3/sites"
BING = "https://ssl.bing.com/webmaster/api.svc/json/"


def log(*a):
    print(" ".join(str(x) for x in a), flush=True)


def http(url, data=None, headers=None, method=None, tries=5, raw=False):
    """Small JSON HTTP helper with retry on network errors and 429/5xx."""
    for i in range(tries):
        try:
            req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
            with urllib.request.urlopen(req, timeout=60) as r:
                b = r.read()
                return b if raw else (json.loads(b) if b else {})
        except urllib.error.HTTPError as e:
            if e.code in (400, 401, 403, 404) or i == tries - 1:
                raise
            time.sleep(2 * (i + 1))
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(2 * (i + 1))


def dom(u):
    """'sc-domain:example.com', 'https://www.example.com/' -> 'example.com'"""
    u = u.lower().replace("sc-domain:", "")
    u = re.sub(r"^https?://", "", u).split("/")[0]
    return re.sub(r"^www\.", "", u)


def windows(tz):
    end = datetime.now(ZoneInfo(tz)).date() - timedelta(days=2)  # last full day with data
    w = {"c28": (end - timedelta(27), end), "p28": (end - timedelta(55), end - timedelta(28)),
         "c90": (end - timedelta(89), end), "p90": (end - timedelta(179), end - timedelta(90))}
    return end, {k: (str(a), str(b)) for k, (a, b) in w.items()}


# ---------------------------------------------------------------- Google
def google_headers(token_path):
    if not os.path.exists(token_path):
        sys.exit(f"No Google token at {token_path}. Run: python3 scripts/google_auth.py")
    t = json.load(open(token_path))
    body = urllib.parse.urlencode({"client_id": t["client_id"], "client_secret": t["client_secret"],
                                   "refresh_token": t["refresh_token"], "grant_type": "refresh_token"}).encode()
    tok = http(t.get("token_uri", "https://oauth2.googleapis.com/token"), body)["access_token"]
    return {"Authorization": "Bearer " + tok, "Content-Type": "application/json"}


def fetch_google(gh, W, excluded):
    sites = http(GSC, headers=gh).get("siteEntry", [])
    log("Google properties:", len(sites))

    def one(s):
        d, url = dom(s["siteUrl"]), s["siteUrl"]
        if s.get("permissionLevel") == "siteUnverifiedUser":
            return d, url, None
        o = {}
        try:
            for k, (a, b) in W.items():
                q = GSC + "/" + urllib.parse.quote(url, safe="") + "/searchAnalytics/query"
                row = (http(q, json.dumps({"startDate": a, "endDate": b}).encode(), gh).get("rows") or [{}])[0]
                o["c_" + k] = int(row.get("clicks", 0))
                o["i_" + k] = int(row.get("impressions", 0))
            return d, url, o
        except Exception as e:
            return d, url, {"error": str(e)[:80]}

    wanted = [s for s in sites if not s["siteUrl"].startswith("sc-creator-profile") and not excluded(dom(s["siteUrl"]))]
    with ThreadPoolExecutor(8) as ex:
        res = list(ex.map(one, wanted))
    res = [one({"siteUrl": u}) if (o and "error" in o) else (d, u, o) for d, u, o in res]  # retry once
    data, props = {}, {}
    for d, u, o in res:
        props.setdefault(d, []).append(u)
        if o and "error" not in o and (d not in data or o["c_c90"] > data[d]["c_c90"]):
            data[d] = o  # keep the property with the most traffic (www vs non-www vs domain)
    log("Google sites with data:", len(data), "| errors:", sum(1 for _, _, o in res if o and "error" in o))
    return data, props


# ---------------------------------------------------------------- Bing
def bing_date(s):
    return datetime.fromtimestamp(int(re.search(r"-?\d+", s).group()) / 1000, tz=timezone.utc).date()


def fetch_bing(key, W, excluded):
    sites = http(BING + "GetUserSites?apikey=" + key)["d"]
    props = {}
    for s in sites:
        props.setdefault(dom(s["Url"]), []).append(s["Url"])
    ver = [s for s in sites if s.get("IsVerified") and not excluded(dom(s["Url"]))]
    log("Bing sites:", len(sites), "| verified:", len(ver))

    def one(s):
        try:
            time.sleep(0.4)  # Bing rate-limits hard
            rows = http(BING + "GetRankAndTrafficStats?apikey=" + key + "&siteUrl=" + urllib.parse.quote(s["Url"], safe=""))["d"]
            o = {}
            for k, (a, b) in W.items():
                rr = [r for r in rows if date.fromisoformat(a) <= bing_date(r["Date"]) <= date.fromisoformat(b)]
                o["c_" + k] = sum(r["Clicks"] for r in rr)
                o["i_" + k] = sum(r["Impressions"] for r in rr)
            return dom(s["Url"]), o
        except Exception as e:
            return dom(s["Url"]), {"error": str(e)[:60]}

    with ThreadPoolExecutor(3) as ex:
        out = list(ex.map(one, ver))
    out += [one(s) for s, (_, o) in zip(ver, out) if "error" in o]  # retry once
    data = {}
    for d, o in out:
        if "error" not in o and (d not in data or o["c_c90"] > data[d]["c_c90"]):
            data[d] = o
    log("Bing sites with data:", len(data))
    return data, props


# ---------------------------------------------------------------- expired domains
def nxdomain(d):
    """True only if both Cloudflare and Google DNS say the domain does not exist."""
    urls = ["https://cloudflare-dns.com/dns-query?type=NS&name=" + d,
            "https://dns.google/resolve?type=NS&name=" + d]
    try:
        return all(http(u, headers={"accept": "application/dns-json"}, tries=2).get("Status") == 3 for u in urls)
    except Exception:
        return False  # unsure -> never treat as expired


def find_expired(domains):
    with ThreadPoolExecutor(16) as ex:
        first = [d for d, v in zip(domains, ex.map(nxdomain, domains)) if v]
    if not first:
        return []
    log(f"{len(first)} domain(s) look expired, re-checking in 60s to rule out a DNS blip...")
    time.sleep(60)
    with ThreadPoolExecutor(16) as ex:
        return [d for d, v in zip(first, ex.map(nxdomain, first)) if v]


def remove_expired(expired, gh, gprops, bkey, bprops):
    done = {"google": [], "bing": [], "errors": []}
    for d in expired:
        for u in gprops.get(d, []):
            try:
                http(GSC + "/" + urllib.parse.quote(u, safe=""), method="DELETE", headers=gh, raw=True)
                done["google"].append(u)
            except Exception as e:
                done["errors"].append(["google", u, str(e)[:80]])
        for u in bprops.get(d, []):
            try:
                http(BING + "RemoveSite?apikey=" + bkey, data=json.dumps({"siteUrl": u}).encode(), method="POST",
                     headers={"Content-Type": "application/json; charset=utf-8"}, raw=True)
                done["bing"].append(u)
            except Exception as e:
                done["errors"].append(["bing", u, str(e)[:80]])
    return done


# ---------------------------------------------------------------- demo data
def demo_data():
    random.seed(7)
    names = ["example-shop.com", "my-blog.net", "tools.example.org", "recipes-hub.com", "city-guide.co",
             "salary-index.com", "dentist-directory.com", "pet-care.org", "travel-notes.net", "calculator.app",
             "school-finder.com", "weather-now.io"]
    G, B = {}, {}
    for i, n in enumerate(names):
        base = int(4000 / (i + 1))
        g = {k: int(base * random.uniform(0.6, 1.4) * (3.2 if "90" in k else 1)) for k in ("c_c28", "c_p28", "c_c90", "c_p90")}
        g.update({"i_" + k[2:]: v * random.randint(15, 40) for k, v in g.items()})
        G[n] = g
        if i % 4 != 3:
            B[n] = {k: int(v * random.uniform(0.08, 0.3)) for k, v in g.items()}
    groups = {n: ("Directories" if "directory" in n or "finder" in n else "Tools" if "calc" in n or "tools" in n or "salary" in n else "Content") for n in names}
    return G, B, groups


# ---------------------------------------------------------------- workbook
def write_workbook(path, rows, group_names, W, end, notes):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    n, last = len(rows), len(rows) + 1
    wb = Workbook()
    hf, hfill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="1F4E78")

    def head(ws, cols, widths):
        ws.append(cols)
        for i, c in enumerate(ws[1], 1):
            c.font, c.fill = hf, hfill
            c.alignment = Alignment(wrap_text=True, vertical="center")
            ws.column_dimensions[get_column_letter(i)].width = widths[i - 1] if i <= len(widths) else 12
        ws.freeze_panes = "C2"

    summary = wb.active
    summary.title = "Summary"
    al = wb.create_sheet("All sites")
    grp = wb.create_sheet("By group")
    nt = wb.create_sheet("Notes")

    head(al, ["Domain", "Group", "Google 28d", "Google prev 28d", "Google 3mo", "Google prev 3mo", "Google impr 28d",
              "Bing 28d", "Bing prev 28d", "Bing 3mo", "Bing prev 3mo", "Bing impr 28d", "Total 28d", "Total prev 28d",
              "28d chg %", "Total 3mo", "Total prev 3mo", "3mo chg %", "Bing share 28d"], [30, 16] + [11] * 17)
    for i, r in enumerate(rows, 2):
        al.append(r + [f"=SUM(C{i},H{i})", f"=SUM(D{i},I{i})", f'=IF(N{i}=0,"",(M{i}-N{i})/N{i})', f"=SUM(E{i},J{i})",
                       f"=SUM(F{i},K{i})", f'=IF(Q{i}=0,"",(P{i}-Q{i})/Q{i})', f'=IF(M{i}=0,"",H{i}/M{i})'])
        for col in "ORS":
            al[f"{col}{i}"].number_format = "0%"
        for col in "CDEFGHIJKLMNPQ":
            al[f"{col}{i}"].number_format = "#,##0"

    head(summary, ["Domain", "Group", "Google 28d", "Bing 28d", "Google + Bing 28d", "Google 3mo", "Bing 3mo", "Google + Bing 3mo"],
         [30, 16, 12, 12, 16, 12, 12, 16])
    for i in range(2, last + 1):
        summary.append([f"='All sites'!A{i}", f"='All sites'!B{i}", f"=N('All sites'!C{i})", f"=N('All sites'!H{i})",
                        f"=C{i}+D{i}", f"=N('All sites'!E{i})", f"=N('All sites'!J{i})", f"=F{i}+G{i}"])
        for col in "CDEFGH":
            summary[f"{col}{i}"].number_format = "#,##0"

    head(grp, ["Group", "Sites", "Google 28d", "Google prev", "Bing 28d", "Bing prev", "Total 28d", "Total prev", "Chg %",
               "Total 3mo", "Total prev 3mo", "3mo chg %"], [18] + [12] * 11)
    grp.freeze_panes = None
    R = f"'All sites'!B$2:B${last}"
    for j, g in enumerate(group_names, 2):
        grp.append([g, f"=COUNTIF({R},A{j})"] + [f"=SUMIF({R},$A{j},'All sites'!{c}$2:{c}${last})" for c in "CDHIMN"]
                   + [f'=IF(H{j}=0,"",(G{j}-H{j})/H{j})', f"=SUMIF({R},$A{j},'All sites'!P$2:P${last})",
                      f"=SUMIF({R},$A{j},'All sites'!Q$2:Q${last})", f'=IF(K{j}=0,"",(J{j}-K{j})/K{j})'])
    t = len(group_names) + 2
    grp.append(["TOTAL"] + [f"=SUM({c}2:{c}{t-1})" for c in "BCDEFGH"] + [f'=IF(H{t}=0,"",(G{t}-H{t})/H{t})',
               f"=SUM(J2:J{t-1})", f"=SUM(K2:K{t-1})", f'=IF(K{t}=0,"",(J{t}-K{t})/K{t})'])
    for row in grp.iter_rows(min_row=2):
        for c in row[1:]:
            c.number_format = "0%" if c.column_letter in "IL" else "#,##0"
    for c in grp[t]:
        c.font = Font(bold=True)

    nt.column_dimensions["A"].width = 140
    for line in notes:
        nt.append([line])
        nt[f"A{nt.max_row}"].alignment = Alignment(wrap_text=True, vertical="top")
    wb.save(path)


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="config.json", help="config file (default: ./config.json, optional)")
    ap.add_argument("--google-token", default=DEFAULT_TOKEN)
    ap.add_argument("--out-dir", default=None)
    ap.add_argument("--demo", action="store_true", help="use fake data, no accounts needed")
    ap.add_argument("--skip-google", action="store_true")
    ap.add_argument("--skip-bing", action="store_true")
    ap.add_argument("--check-expired", action="store_true", help="list domains that no longer resolve (read-only)")
    ap.add_argument("--remove-expired", action="store_true", help="remove expired domains from GSC + Bing")
    ap.add_argument("--yes", action="store_true", help="don't ask before removing (for scheduled runs)")
    ap.add_argument("--open", action="store_true", help="open the workbook when done")
    a = ap.parse_args()

    cfg = json.load(open(a.config)) if os.path.exists(a.config) else {}
    exc = [e.lower() for e in cfg.get("exclude", [])]
    excluded = lambda d: any(d == e or d.endswith("." + e) for e in exc)
    groups = {k.lower(): v for k, v in cfg.get("groups", {}).items()}
    tz = cfg.get("timezone") or os.environ.get("TZ") or "UTC"
    out_dir = a.out_dir or cfg.get("output_dir") or "reports"
    os.makedirs(out_dir, exist_ok=True)
    end, W = windows(tz)
    log("Date range:", W["c28"][0], "to", W["c28"][1])

    gh = bkey = None
    G, GP, B, BP = {}, {}, {}, {}
    if a.demo:
        G, B, groups = demo_data()
    else:
        if not a.skip_google:
            gh = google_headers(a.google_token)
            G, GP = fetch_google(gh, W, excluded)
        if not a.skip_bing:
            bkey = os.environ.get("BING_API_KEY") or cfg.get("bing_api_key")
            if not bkey:
                sys.exit("No Bing key. Set BING_API_KEY, or run with --skip-bing.")
            B, BP = fetch_bing(bkey, W, excluded)

    # expired domains
    expired, removed = [], {}
    if (a.check_expired or a.remove_expired) and not a.demo:
        keep = set(cfg.get("never_remove", []))
        cands = sorted(d for d in set(GP) | set(BP) if "." in d and d not in keep and not excluded(d))
        expired = find_expired(cands)
        log("Expired domains:", len(expired), expired)
        cap = int(cfg.get("safety_cap", 25))
        if a.remove_expired and expired:
            if len(expired) > cap:
                log(f"SAFETY: {len(expired)} expired domains is more than safety_cap ({cap}). Nothing removed.")
            elif a.yes or input(f"Remove these {len(expired)} domain(s) from Search Console and Bing? [y/N] ").strip().lower() == "y":
                removed = remove_expired(expired, gh or {}, GP, bkey or "", BP)
                log("Removed:", {k: len(v) for k, v in removed.items()})

    # rows
    gv = lambda D, d, k: (D.get(d) or {}).get(k)
    gone = set(expired) if removed else set()
    rows = []
    for d in sorted(set(G) | set(B)):
        if d in gone:
            continue
        rows.append([d, groups.get(d, "All sites"),
                     gv(G, d, "c_c28"), gv(G, d, "c_p28"), gv(G, d, "c_c90"), gv(G, d, "c_p90"), gv(G, d, "i_c28"),
                     gv(B, d, "c_c28"), gv(B, d, "c_p28"), gv(B, d, "c_c90"), gv(B, d, "c_p90"), gv(B, d, "i_c28")])
    rows.sort(key=lambda r: -((r[2] or 0) + (r[7] or 0)))
    group_names = sorted({r[1] for r in rows})

    fmt = lambda s: date.fromisoformat(s).strftime("%d %b").lstrip("0")
    nog = [r[0] for r in rows if r[2] is None]
    nob = [r[0] for r in rows if r[7] is None]
    notes = [
        "Google Search Console + Bing Webmaster Tools clicks. Made with github.com/ivancyso/claude-skill-search-console-bing-report",
        f"28d = {fmt(W['c28'][0])} to {fmt(W['c28'][1])} {end.year}; previous 28d = {fmt(W['p28'][0])} to {fmt(W['p28'][1])}.",
        f"3mo = {fmt(W['c90'][0])} to {fmt(W['c90'][1])}; previous 3mo = {fmt(W['p90'][0])} to {fmt(W['p90'][1])}.",
        ("Expired domains: not checked (use --check-expired)" if not (a.check_expired or a.remove_expired)
         else f"Expired domains found ({len(expired)}): " + (", ".join(expired) or "none")),
        f"Removed this run: {sum(len(v) for k, v in removed.items() if k != 'errors')} properties" if removed else "Removed this run: none",
        f"Sites without Google data ({len(nog)}): " + ", ".join(nog),
        f"Sites without Bing data ({len(nob)}): " + ", ".join(nob),
    ]
    out = os.path.join(out_dir, f"search_console_bing_report_{end}.xlsx")
    write_workbook(out, rows, group_names, W, end, notes)

    def s(i, g=None):
        return sum((r[i] or 0) for r in rows if g is None or r[1] == g)

    def chg(x, y):
        return round((x - y) / y * 100, 1) if y else None

    summ = {"file": out, "date_range": W["c28"], "sites": len(rows),
            "google_28d": s(2), "google_chg28_pct": chg(s(2), s(3)),
            "bing_28d": s(7), "bing_chg28_pct": chg(s(7), s(8)),
            "total_28d": s(2) + s(7), "total_chg28_pct": chg(s(2) + s(7), s(3) + s(8)),
            "total_3mo": s(4) + s(9), "total_chg3mo_pct": chg(s(4) + s(9), s(5) + s(10)),
            "groups": {g: {"28d": s(2, g) + s(7, g), "chg28_pct": chg(s(2, g) + s(7, g), s(3, g) + s(8, g))} for g in group_names},
            "top10": [[r[0], (r[2] or 0) + (r[7] or 0), (r[3] or 0) + (r[8] or 0)] for r in rows[:10]],
            "expired": expired, "removed": removed, "no_google": len(nog), "no_bing": len(nob)}
    json.dump(summ, open(os.path.join(out_dir, "last_summary.json"), "w"), indent=1)
    if a.open:
        opener = {"darwin": ["open"], "win32": ["cmd", "/c", "start", ""]}.get(sys.platform, ["xdg-open"])
        subprocess.run(opener + [out])
    log("DONE", out)
    log(json.dumps({k: summ[k] for k in ("google_28d", "google_chg28_pct", "bing_28d", "bing_chg28_pct",
                                          "total_28d", "total_chg28_pct", "total_3mo", "total_chg3mo_pct")}))


if __name__ == "__main__":
    main()
