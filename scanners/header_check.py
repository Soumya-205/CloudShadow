"""Step 4: read each homepage's HTTP headers, cookie names and script domains.

One normal page load per site, 3 seconds apart, with an honest User-Agent.
We keep only header names/values that hint at a provider, cookie NAMES
(never their values), and the domains that scripts load from.
"""
import json
import re
import time
from pathlib import Path
from urllib.parse import urlparse

import requests

SITES = {
    "IndiGo": "https://www.goindigo.in/",
    "Air India": "https://www.airindia.com/",
    "SBI": "https://www.onlinesbi.sbi/",
    "HDFC Bank": "https://www.hdfcbank.com/",
    "ICICI Bank": "https://www.icicibank.com/",
    "PhonePe": "https://www.phonepe.com/",
    "Paytm": "https://paytm.com/",
    "IRCTC": "https://www.irctc.co.in/",
    "DigiLocker": "https://www.digilocker.gov.in/",
    "NPCI": "https://www.npci.org.in/",
}

# Clue -> (provider, what it tells us). "edge" = the CDN in front,
# "backend" = where the site itself probably runs.
HEADER_CLUES = {
    "cf-ray": ("Cloudflare", "edge"),
    "akamai-grn": ("Akamai", "edge"),
    "x-akamai-transformed": ("Akamai", "edge"),
    "x-amz-cf-id": ("AWS CloudFront", "edge"),
    "x-amz-cf-pop": ("AWS CloudFront", "edge"),
    "x-amz-request-id": ("AWS S3", "backend"),
    "x-amz-id-2": ("AWS S3", "backend"),
    "x-amzn-requestid": ("AWS API Gateway/Lambda", "backend"),
    "x-azure-ref": ("Azure Front Door", "edge"),
    "x-msedge-ref": ("Azure CDN", "edge"),
    "x-ms-request-id": ("Azure", "backend"),
    "x-goog-generation": ("Google Cloud Storage", "backend"),
    "x-guploader-uploadid": ("Google Cloud", "backend"),
    "x-served-by": ("Fastly (maybe)", "edge"),
    "x-vercel-id": ("Vercel", "backend"),
    "x-iinfo": ("Imperva", "edge"),
}
SERVER_CLUES = {
    "akamaighost": ("Akamai", "edge"),
    "cloudflare": ("Cloudflare", "edge"),
    "amazons3": ("AWS S3", "backend"),
    "awselb": ("AWS load balancer", "backend"),
    "gws": ("Google", "backend"),
    "microsoft-iis": ("Windows server (IIS)", "backend"),
}
COOKIE_CLUES = {
    "AWSALB": ("AWS load balancer", "backend"),
    "AWSALBCORS": ("AWS load balancer", "backend"),
    "ARRAffinity": ("Azure App Service", "backend"),
    "GCLB": ("Google Cloud load balancer", "backend"),
    "__cf_bm": ("Cloudflare", "edge"),
    "ak_bmsc": ("Akamai", "edge"),
    "bm_sz": ("Akamai", "edge"),
    "_abck": ("Akamai", "edge"),
    "BIGipServer": ("F5 load balancer (often own datacenter)", "backend"),
    "TS01": ("F5 firewall (often own datacenter)", "backend"),
    "visid_incap": ("Imperva", "edge"),
}
STORAGE_HINTS = {
    "blob.core.windows.net": "Azure Storage",
    "azureedge.net": "Azure CDN",
    "s3.amazonaws.com": "AWS S3",
    "cloudfront.net": "AWS CloudFront",
    "storage.googleapis.com": "Google Cloud Storage",
    "akamaized.net": "Akamai",
}

session = requests.Session()
session.headers["User-Agent"] = "CloudShadow-research/0.1 (passive one-page check)"

results = {}
for service, url in SITES.items():
    time.sleep(3)
    print(f"\n== {service}")
    try:
        r = session.get(url, timeout=20)
    except requests.RequestException as e:
        print("  could not load:", type(e).__name__)
        results[service] = {"error": type(e).__name__}
        continue

    clues = []
    for name, value in r.headers.items():
        low = name.lower()
        if low in HEADER_CLUES:
            clues.append((*HEADER_CLUES[low], f"header {name}"))
        if low == "server":
            for key, clue in SERVER_CLUES.items():
                if key in value.lower():
                    clues.append((*clue, f"Server: {value}"))
        if low == "via" and "cloudfront" in value.lower():
            clues.append(("AWS CloudFront", "edge", "Via header"))

    cookie_names = sorted({c.name for c in session.cookies})
    for cookie in cookie_names:
        for key, clue in COOKIE_CLUES.items():
            if cookie.startswith(key):
                clues.append((*clue, f"cookie {cookie}"))

    script_hosts = sorted({
        urlparse(src).hostname or ""
        for src in re.findall(r'<script[^>]+src=["\']([^"\']+)', r.text, re.I)
        if src.startswith("http") or src.startswith("//")
    } - {""})
    for host in script_hosts:
        for key, provider in STORAGE_HINTS.items():
            if host.endswith(key):
                clues.append((provider, "asset storage", f"script from {host}"))

    print(f"  status {r.status_code}, final page on {urlparse(r.url).hostname}")
    print(f"  Server header: {r.headers.get('Server', '(none)')}")
    for provider, role, evidence in sorted(set(clues)):
        print(f"  [{role}] {provider}  <- {evidence}")
    if not clues:
        print("  no provider clues in headers or cookies")
    print(f"  scripts load from {len(script_hosts)} domains")

    results[service] = {
        "status": r.status_code,
        "final_host": urlparse(r.url).hostname,
        "server": r.headers.get("Server"),
        "clues": sorted(set(clues)),
        "cookie_names": cookie_names,
        "script_domains": script_hosts,
    }
    session.cookies.clear()

Path("data").mkdir(exist_ok=True)
Path("data/headers.json").write_text(json.dumps(results, indent=2))
print("\nSaved results to data/headers.json")
