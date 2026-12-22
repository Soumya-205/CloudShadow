"""CloudShadow combined scanner.

For each service: collect clues from DNS, network owner, headers and
certificate logs, then add up points to get one best guess for
  - the front door (the CDN visitors reach first)
  - the backend (where the service itself seems to run)
Passive and slow. IP addresses are used in memory only, never printed or saved.
"""
import ipaddress
import json
import re
import time
from collections import Counter
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

import requests

SERVICES = {
    "IndiGo": "goindigo.in",
    "Air India": "airindia.com",
    "SBI": "onlinesbi.sbi",
    "HDFC Bank": "hdfcbank.com",
    "ICICI Bank": "icicibank.com",
    "PhonePe": "phonepe.com",
    "Paytm": "paytm.com",
    "IRCTC": "irctc.co.in",
    "DigiLocker": "digilocker.gov.in",
    "NPCI": "npci.org.in",
}

# ---------- 1. What each clue means ----------
CDN_NAMES = {  # words inside a CNAME
    "akamai": "Akamai", "edgekey": "Akamai", "edgesuite": "Akamai",
    "cloudflare": "Cloudflare", "cloudfront": "AWS CloudFront",
    "azureedge": "Azure CDN", "azurefd": "Azure CDN", "fastly": "Fastly",
}
CDN_HEADERS = {
    "cf-ray": "Cloudflare", "akamai-grn": "Akamai",
    "x-akamai-transformed": "Akamai", "x-amz-cf-id": "AWS CloudFront",
    "x-azure-ref": "Azure CDN", "x-iinfo": "Imperva",
}
BACKEND_COOKIES = {  # start of a cookie's name
    "AWSALB": "AWS", "ARRAffinity": "Azure", "GCLB": "Google Cloud",
    "BIGipServer": "Own datacenter", "TS01": "Own datacenter",
}
CDN_NETWORKS = {"20940": "Akamai", "16625": "Akamai", "13335": "Cloudflare"}
BACKEND_NETWORKS = {
    "16509": "AWS", "14618": "AWS", "8075": "Azure",
    "15169": "Google Cloud", "396982": "Google Cloud",
    "45644": "Own datacenter",  # SBI
    "17436": "Own datacenter",  # ICICI
    "45596": "Own datacenter",  # CRIS (Indian Railways)
}
DNS_HOSTS = {"awsdns": "AWS", "azure-dns": "Azure", "googledomains": "Google Cloud"}
CERT_ISSUERS = {"Amazon": "AWS", "Microsoft Azure": "Azure"}

DATA = Path("data")
CERT_CACHE = DATA / "cert_cache.json"
session = requests.Session()
session.headers["User-Agent"] = "CloudShadow-research/0.2 (passive one-page check)"


# ---------- 2. Small helpers that ask one question each ----------
def dns(name, kind):
    """Ask Google's public DNS. Returns a list of (type number, answer)."""
    for attempt in range(2):
        time.sleep(1)
        try:
            r = session.get("https://dns.google/resolve",
                            params={"name": name, "type": kind}, timeout=15)
            r.raise_for_status()
            return [(a["type"], a["data"].strip('"')) for a in r.json().get("Answer", [])]
        except (requests.RequestException, ValueError):
            pass
    print(f"  (DNS did not answer for {name} {kind})")
    return []


def load_cloudfront_ranges():
    """Amazon publishes its address ranges. We need the CloudFront ones,
    because CloudFront and normal AWS servers share one network number."""
    r = session.get("https://ip-ranges.amazonaws.com/ip-ranges.json", timeout=30)
    r.raise_for_status()
    return [ipaddress.ip_network(p["ip_prefix"]) for p in r.json()["prefixes"]
            if p["service"] == "CLOUDFRONT"]


def network_of(host, cloudfront_ranges):
    """Return (kind, provider) for the network serving a host."""
    addresses = [data for kind, data in dns(host, "A") if kind == 1]
    if not addresses:
        return None, None
    ip = addresses[0]
    if any(ipaddress.ip_address(ip) in block for block in cloudfront_ranges):
        return "cdn", "AWS CloudFront"
    backwards = ".".join(reversed(ip.split(".")))
    answer = dns(f"{backwards}.origin.asn.cymru.com", "TXT")
    if not answer:
        return None, None
    asn = answer[0][1].split("|")[0].split()[0]
    if asn in CDN_NETWORKS:
        return "cdn", CDN_NETWORKS[asn]
    if asn in BACKEND_NETWORKS:
        return "backend", BACKEND_NETWORKS[asn]
    return "unknown", f"AS{asn}"


def load_homepage(domain):
    """Load the homepage once. Returns (final host, headers, cookie names, note)."""
    host = "www." + domain
    session.cookies.clear()
    try:
        r = session.get(f"https://{host}/", timeout=20)
    except requests.RequestException as e:
        # Even if the last page fails, we know which host we were sent to.
        if e.request is not None:
            host = urlparse(e.request.url).hostname or host
        return host, {}, [], type(e).__name__
    names = sorted({c.name for c in session.cookies})
    return urlparse(r.url).hostname, r.headers, names, f"status {r.status_code}"


def cert_issuers(domain, cache):
    """Count certificates per issuer. Good answers are kept for 7 days."""
    today = date.today()
    saved = cache.get(domain)
    if saved and (today - date.fromisoformat(saved["date"])).days < 7:
        return saved["issuers"]
    for attempt in range(2):
        time.sleep(5)
        try:
            r = session.get("https://crt.sh/", timeout=60, params={
                "q": f"%.{domain}", "output": "json", "exclude": "expired"})
            r.raise_for_status()
            certs = {c["serial_number"]: c["issuer_name"] for c in r.json()}
        except (requests.RequestException, ValueError):
            continue
        issuers = Counter()
        for issuer in certs.values():
            org = re.search(r'O="?([^",]+)', issuer)
            issuers[org.group(1).strip() if org else "unknown"] += 1
        cache[domain] = {"date": today.isoformat(), "issuers": dict(issuers)}
        CERT_CACHE.write_text(json.dumps(cache, indent=2))
        return dict(issuers)
    return saved["issuers"] if saved else None  # an old answer beats none


# ---------- 3. Collect clues for one service ----------
def collect(domain, cloudfront_ranges, cache):
    """Each clue is (role, provider, points, direct?, what we saw)."""
    clues, gaps = [], []
    host, headers, cookies, note = load_homepage(domain)
    if not headers:
        gaps.append(f"homepage did not load ({note})")
    # If the site moved (hdfcbank.com -> hdfc.bank.in), follow it.
    root = domain if host.endswith(domain) else host.removeprefix("www.")

    # Front door: names, then headers, then network
    for kind, target in dns(host, "CNAME") + dns(host, "A"):
        for word, cdn in CDN_NAMES.items():
            if kind == 5 and word in target.lower():
                clues.append(("front", cdn, 3, True, f"website name points to {cdn}"))
    for header, cdn in CDN_HEADERS.items():
        if header in headers:
            clues.append(("front", cdn, 3, True, f"header {header}"))
    kind, owner = network_of(host, cloudfront_ranges)
    if kind == "cdn":
        clues.append(("front", owner, 2, False, f"website is on {owner}'s network"))
    behind_cdn = any(c[0] == "front" for c in clues)
    if not behind_cdn and kind == "backend":
        clues.append(("back", owner, 3, True, "website is served straight from this network"))
    elif not behind_cdn and kind == "unknown":
        gaps.append(f"website is on a network we don't know yet ({owner})")

    # Backend: cookies, bare domain, DNS host, certificates
    for cookie in cookies:
        for start, provider in BACKEND_COOKIES.items():
            if cookie.startswith(start):
                clues.append(("back", provider, 3, True, f"cookie name starts with {start}"))
    if behind_cdn:
        kind, owner = network_of(root, cloudfront_ranges)
        if kind == "backend":
            clues.append(("back", owner, 2, False, "bare domain is on this network"))
    nameservers = " ".join(data for _, data in dns(root, "NS")).lower()
    for word, provider in DNS_HOSTS.items():
        if word in nameservers:
            clues.append(("back", provider, 1, False, "its DNS is hosted there"))
    issuers = cert_issuers(root, cache)
    if issuers is None:
        gaps.append("certificate log did not answer")
    for issuer, count in (issuers or {}).items():
        if issuer in CERT_ISSUERS:
            points = 2 if count >= 10 else 1
            clues.append(("back", CERT_ISSUERS[issuer], points, False,
                          f"certificates issued by {issuer}: {count}"))
    return host, sorted(set(clues)), gaps


# ---------- 4. Turn clues into one guess ----------
def best_guess(clues, role):
    scores, direct = Counter(), set()
    for clue_role, provider, points, is_direct, _ in clues:
        if clue_role == role:
            scores[provider] += points
            if is_direct:
                direct.add(provider)
    if not scores:
        return {"provider": "Unknown", "confidence": "None", "points": 0, "also_seen": []}
    ranked = scores.most_common()
    provider, points = ranked[0]
    # High needs direct proof. Hints alone never get past Medium.
    if provider in direct and points >= 3:
        level = "High"
    elif points >= 2:
        level = "Medium"
    else:
        level = "Low"
    # If the second-placed provider is within 1 point, be less sure.
    if len(ranked) > 1 and points - ranked[1][1] <= 1:
        level = {"High": "Medium", "Medium": "Low", "Low": "Low"}[level]
    return {"provider": provider, "confidence": level, "points": points,
            "also_seen": [name for name, _ in ranked[1:]]}


# ---------- 5. Run everything ----------
def main():
    DATA.mkdir(exist_ok=True)
    cache = json.loads(CERT_CACHE.read_text()) if CERT_CACHE.exists() else {}
    cloudfront_ranges = load_cloudfront_ranges()
    results = {}
    for service, domain in SERVICES.items():
        print(f"\n== {service}")
        host, clues, gaps = collect(domain, cloudfront_ranges, cache)
        front, back = best_guess(clues, "front"), best_guess(clues, "back")
        if not front["points"] and any("served straight" in c[4] for c in clues):
            front.update(provider="No CDN seen", confidence="Medium")
        for role, provider, points, _, seen in clues:
            print(f"  [{role}] {provider} +{points}: {seen}")
        for gap in gaps:
            print(f"  [gap] {gap}")
        results[service] = {
            "final_host": host, "front_door": front, "backend": back,
            "clues": [{"role": c[0], "provider": c[1], "points": c[2], "seen": c[4]} for c in clues],
            "gaps": gaps,
        }

    print(f"\n{'SERVICE':<12}{'FRONT DOOR':<26}{'BACKEND':<26}ALSO SEEN")
    for service, r in results.items():
        cells = []
        for part in (r["front_door"], r["backend"]):
            cells.append(f"{part['provider']} ({part['confidence']})")
        also = ", ".join(r["front_door"]["also_seen"] + r["backend"]["also_seen"])
        print(f"{service:<12}{cells[0]:<26}{cells[1]:<26}{also or '-'}")

    out = DATA / f"scan-{date.today().isoformat()}.json"
    out.write_text(json.dumps({"date": date.today().isoformat(), "services": results}, indent=2))
    print(f"\nSaved to {out}")


if __name__ == "__main__":
    main()