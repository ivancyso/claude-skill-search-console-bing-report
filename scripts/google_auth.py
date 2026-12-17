#!/usr/bin/env python3
"""One-time Google sign-in for the report.

1. In Google Cloud Console, enable the "Google Search Console API" and create an
   OAuth client ID of type "Desktop app". Download it as client_secret.json.
2. pip install google-auth-oauthlib
3. python3 scripts/google_auth.py client_secret.json
   (add --allow-remove only if you want --remove-expired to work)

A browser window opens; sign in with the Google account that owns your
Search Console properties. The token is saved to
~/.config/search-console-bing-report/google_token.json
"""
import argparse, os, sys

try:
    from google_auth_oauthlib.flow import InstalledAppFlow
except ImportError:
    sys.exit("Run: pip install google-auth-oauthlib")

ap = argparse.ArgumentParser()
ap.add_argument("client_secret", help="path to the OAuth client JSON you downloaded")
ap.add_argument("--allow-remove", action="store_true",
                help="full Search Console access (needed only to remove expired properties)")
a = ap.parse_args()

scope = "https://www.googleapis.com/auth/webmasters" + ("" if a.allow_remove else ".readonly")
creds = InstalledAppFlow.from_client_secrets_file(a.client_secret, [scope]).run_local_server(port=0)

out = os.path.join(os.path.expanduser("~"), ".config", "search-console-bing-report", "google_token.json")
os.makedirs(os.path.dirname(out), exist_ok=True)
with open(out, "w") as f:
    f.write(creds.to_json())
os.chmod(out, 0o600)
print("Saved", out, "| scope:", scope)
