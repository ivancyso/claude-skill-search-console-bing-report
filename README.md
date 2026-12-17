# Claude Skill: Google Search Console + Bing Webmaster Tools Report for All Your Sites

[繁體中文](README.zh-Hant.md)

A free Claude skill (and plain Python script) that pulls **Google Search Console** and **Bing Webmaster Tools** data for **every site you own** and puts it in one Excel report: clicks and impressions per site, last 28 days vs the 28 days before, last 3 months vs the 3 months before, with totals by group.

Built for people who run many sites: SEO consultants, agencies, and anyone with a portfolio of niche or programmatic sites. I use it every week on 500+ of my own sites.

![Report summary sheet](assets/report-summary.png)

## What it does

- Reads **all** your Search Console properties and Bing Webmaster sites through the official APIs.
- Merges `www`, non-`www` and `sc-domain:` properties into one row per site.
- Compares **28 days vs the previous 28 days** and **3 months vs the previous 3 months**, for Google, Bing and combined.
- Groups sites (e.g. Content / Tools / Directories) and totals each group.
- Leaves out client sites you list in `config.json`.
- Optional: finds **expired domains** (no longer resolve on Cloudflare and Google DNS) and, only if you ask, removes them from Search Console and Bing.
- Read-only by default.

Output: `reports/search_console_bing_report_<date>.xlsx` (sheets: Summary, All sites, By group, Notes) and `reports/last_summary.json`.

## Try it in 10 seconds (no accounts)

```bash
git clone https://github.com/ivancyso/claude-skill-search-console-bing-report
cd claude-skill-search-console-bing-report
pip install openpyxl
python3 scripts/report.py --demo
```

## Install as a Claude skill

**Claude Code**
```bash
git clone https://github.com/ivancyso/claude-skill-search-console-bing-report ~/.claude/skills/search-console-bing-report
```
Then ask Claude: *"Give me the Search Console and Bing report for all my sites."*

**Claude app (claude.ai / desktop)**: download this repo as a ZIP and add it as a custom skill in the app's settings. The script needs to run on your own computer, so Claude Code or the desktop app works best.

## Setup (once)

**1. Install**
```bash
pip install -r requirements.txt
```

**2. Google Search Console access**
1. In [Google Cloud Console](https://console.cloud.google.com/), create a project and enable the **Google Search Console API**.
2. Under *APIs & Services > Credentials*, create an **OAuth client ID** of type **Desktop app** and download the JSON as `client_secret.json`.
3. Sign in once:
   ```bash
   python3 scripts/google_auth.py client_secret.json
   ```
   This saves a read-only token to `~/.config/search-console-bing-report/google_token.json`.
   Add `--allow-remove` only if you want the expired-domain removal to work.

**3. Bing Webmaster Tools access**

In Bing Webmaster Tools, open *Settings > API access*, generate an API key, then:
```bash
export BING_API_KEY="your-key"
```

**4. Optional config**
```bash
cp config.example.json config.json
```
| Key | What it does |
|---|---|
| `exclude` | Domains to leave out (client sites). Subdomains are excluded too. |
| `groups` | `domain: group name`, for the By group sheet. |
| `timezone` | Used to work out "2 days ago" (the last full day of data). |
| `output_dir` | Where reports go. Default `reports`. |
| `never_remove` | Domains that are never treated as expired. |
| `safety_cap` | Removal stops if more domains than this look expired. Default 25. |

## Usage

```bash
python3 scripts/report.py                   # full report
python3 scripts/report.py --skip-bing       # Google only
python3 scripts/report.py --check-expired   # also list expired domains
python3 scripts/report.py --remove-expired  # remove them (asks first)
python3 scripts/report.py --open            # open the workbook when done
```

Run it weekly with cron or a scheduled task. Large accounts take 10-20 minutes because Bing rate-limits its API.

## FAQ

**Is my data sent anywhere?** No. The script talks only to Google's and Bing's APIs (and to public DNS for the expired check). Everything stays on your computer.

**Why does Bing show 0 for some sites?** The site isn't verified in Bing Webmaster Tools, or has no Bing traffic. These sites are listed in the Notes sheet.

**Can I use it without Claude?** Yes. `scripts/report.py` is a normal Python script with no Claude dependency.

## Learn more

- [Google Search Console course](https://www.hdcourse.com/video-course/google-search-console/): what the numbers mean and what to fix next
- [Bing Webmaster Tools course](https://www.hdcourse.com/video-course/bing-webmaster-tool/)
- Need SEO or GEO help for your site? [HDcourse SEO services](https://www.hdcourse.com/seo/seo-company/)

## About

Made by **Ivan So**, AI trainer and SEO consultant at [HDcourse](https://www.hdcourse.com/), Hong Kong. 20+ years in digital marketing and SEO.

MIT License. Issues and pull requests welcome.
