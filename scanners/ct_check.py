import json
import re
import time
from collections import Counter
from pathlib import Path

import requests

DOMAINS={
    "IndiGo": "goindigo.in",
    "Air India": "airindia.com",
    "SBI": "onlinesbi.sbi",
    "HDFC Bank": "hdfc.bank.in",
    "ICICI Bank": "icici.bank.in",
    "PhonePe": "phonepe.com",
    "Paytm": "paytm.com",
    "IRCTC": "irctc.co.in",
    "DigiLocker": "digilocker.gov.in",
    "NPCI": "npci.org.in",
}
#words in the certificate issuer's name->what they suggest
ISSUER_CLUES = {
    "Amazon": "AWS (Amazon certificates only work on AWS services)",
    "Microsoft Azure": "Azure",
    "Cloudflare": "Cloudflare",
    "Google Trust Services": "Google Cloud or Cloudflare (ambiguous)",
}
#words inside subdomain names that hint at a provider
NAME_CLUES = {
    "aws": "AWS", "s3": "AWS", "ec2": "AWS", "eks": "AWS",
    "azure": "Azure", "aks": "Azure",
    "gcp": "Google Cloud", "gke": "Google Cloud",
    "oci": "Oracle Cloud", "akamai": "Akamai", "cdn": "a CDN",
}

def fetch(domain):
    url="https://crt.sh/"
    params={"q": f"%.{domain}", "output": "json", "exclude": "expired"}

    for attempt in range(2):
        try:
            r=requests.get(url, params=params, timeout=90)
            if r.status_code==200:
                return r.json()
        except (requests.RequestException, ValueError):
            pass
        time.sleep(10)
    return None

results = {}
for service, domain in DOMAINS.items():
    time.sleep(5)
    print(f"\n== {service} ({domain})")
    certs = fetch(domain)
    if certs is None:
        print("  crt.sh did not answer, try again later")
        continue

    names = set()
    issuers = Counter()
    for cert in certs:
        org = re.search(r'O=(?:"([^"]+)"|([^,]+))', cert["issuer_name"])
        issuers[(org.group(1) or org.group(2)).strip() if org else "unknown"] += 1
        for name in cert["name_value"].lower().split("\n"):
            names.add(name.lstrip("*."))

    issuer_hints = sorted({hint for issuer in issuers for key, hint in ISSUER_CLUES.items() if key in issuer})
    name_hints = Counter()
    for name in names:
        for part in name.replace("-", ".").split("."):
            if part in NAME_CLUES:
                name_hints[NAME_CLUES[part]] += 1

    print(f"  {len(certs)} valid certificates, {len(names)} unique names")
    print("  issued by:", ", ".join(f"{i} ({n})" for i, n in issuers.most_common(4)))
    for hint in issuer_hints:
        print(f"  [issuer clue] {hint}")
    for hint, count in name_hints.most_common():
        print(f"  [name clue]   {count} subdomain(s) mention {hint}")

    results[service] = {
        "domain": domain,
        "certificates": len(certs),
        "issuers": dict(issuers),
        "issuer_hints": issuer_hints,
        "name_hints": dict(name_hints),
        "subdomains": sorted(names),
    }

Path("data").mkdir(exist_ok=True)
Path("data/ct.json").write_text(json.dumps(results, indent=2))
print("\nSaved results to data/ct.json")