---
name: search-console-bing-report
description: Google Search Console + Bing Webmaster Tools traffic report for ALL your sites at once - clicks, impressions, 28-day and 3-month change, per site and per group, saved as one Excel workbook. Can also find expired domains and remove them from both tools. Use for "report on all my sites", "GSC and Bing data for every site", "which sites grew or dropped", or a weekly multi-site SEO report.
---

# Search Console + Bing report for all your sites

Pulls Google Search Console and Bing Webmaster Tools data for every property the
user has, merges www / non-www / domain properties into one row per site, and
writes an Excel workbook plus a JSON summary. Read-only unless the user asks to
remove expired domains.

## Before the first run (check, don't assume)
1. Python 3.9+ and `openpyxl` (`pip install -r requirements.txt`).
2. Google token at `~/.config/search-console-bing-report/google_token.json`.
   If missing, walk the user through README "Setup" step 2 (OAuth desktop client,
   then `python3 scripts/google_auth.py client_secret.json`). Never ask them to
   paste the client secret or token into chat.
3. Bing API key in the `BING_API_KEY` environment variable (Bing Webmaster Tools >
   Settings > API access). If they only use one engine, use `--skip-google` or
   `--skip-bing`.
4. Optional `config.json` (copy `config.example.json`): `exclude` (client domains
   to leave out, subdomains included), `groups` (domain -> group name),
   `timezone`, `output_dir`, `never_remove`, `safety_cap`.

If the user just wants to see what the output looks like, run `--demo` (no accounts).

## Run
```
python3 scripts/report.py                 # report
python3 scripts/report.py --check-expired # + list domains that no longer resolve
python3 scripts/report.py --open          # open the workbook when done
```
With hundreds of sites it can take 10-20 minutes (Bing is rate-limited). If your
shell has a short timeout, run it in the background and poll the output for `DONE`.

## Reply to the user (short)
Read `<output_dir>/last_summary.json` and report:
- date range written like "18 Nov to 15 Dec" (never 11/18 style)
- Google 28d, Bing 28d, total 28d, each with % change vs the previous 28 days; total 3 months with % change
- one line per group, if groups are set
- top 5-10 sites
- expired domains found, and anything removed or any errors
Then point to the workbook file. Don't paste the whole table.

## Removing expired domains (destructive, ask first)
`--remove-expired` deletes properties from Search Console and Bing for domains that
return NXDOMAIN on both Cloudflare and Google DNS, twice, 60 seconds apart.
- Only run it when the user explicitly asks, after showing them the list from `--check-expired`.
- Needs the Google token made with `--allow-remove` (full Search Console scope).
- Stops if more domains than `safety_cap` (default 25) look expired.
- `--yes` skips the prompt; use it only for a schedule the user set up themselves.

## Workbook
- **Summary**: Google, Bing and combined clicks per site (28d and 3mo)
- **All sites**: every metric, change % and Bing share, as live formulas
- **By group**: totals per group
- **Notes**: date ranges, expired/removed domains, sites missing Google or Bing data

## Gotchas
- Data ends 2 days ago (Search Console's normal delay), in the configured timezone.
- Unverified properties (`siteUnverifiedUser`) return no data; they're listed in Notes.
- A token refresh error means the Google token expired or was revoked: run `google_auth.py` again.
- Bing 429 / throttling: the script retries; very large accounts may still miss a few sites. Run again later.
