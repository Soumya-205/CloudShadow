"""Step 3: find which network (ASN) serves each website.

For each site we get its address, then ask Team Cymru's free DNS service
"which network owns this address?". Only the network name is printed and
saved. The IP address itself is never written down.
"""
import json
import time
from pathlib import Path

import dns.resolver

SITES = {
    "IndiGo": "www.goindigo.in",
    "Air India": "www.airindia.com",
    "SBI": "www.onlinesbi.sbi",
    "HDFC Bank": "www.hdfcbank.com",
    "ICICI Bank": "www.icicibank.com",
    "PhonePe": "www.phonepe.com",
    "Paytm": "www.paytm.com",
    "IRCTC": "www.irctc.co.in",
    "DigiLocker": "www.digilocker.gov.in",
    "NPCI": "www.npci.org.in",
}

# Known networks. Anything else is printed as "other" with its name.
PROVIDERS = {
    "20940": "Akamai", "16625": "Akamai",
    "13335": "Cloudflare",
    "16509": "AWS", "14618": "AWS",
    "8075": "Microsoft Azure",
    "15169": "Google Cloud", "396982": "Google Cloud",
    "45644": "SBI's own network",
    "17436": "ICICI's own network",
    "45596": "CRIS (Indian Railways) own network",
}

# Use one public resolver every time, so results don't depend on your wifi.
resolver = dns.resolver.Resolver(configure=False)
resolver.nameservers = ["8.8.8.8", "1.1.1.1"]


def txt(name):
    time.sleep(1)  # one question per second
    try:
        return [rr.to_text().strip('"') for rr in resolver.resolve(name, "TXT")]
    except Exception:
        return []


def network_of(ip):
    reversed_ip = ".".join(reversed(ip.split(".")))
    answers = txt(f"{reversed_ip}.origin.asn.cymru.com")
    if not answers:
        return None
    asn, _, country, _, _ = [part.strip() for part in answers[0].split("|")]
    asn = asn.split()[0]
    name = txt(f"AS{asn}.asn.cymru.com")
    asn_name = name[0].split("|")[-1].strip() if name else "?"
    return {"asn": asn, "asn_name": asn_name, "registered_in": country}


results = {}
for service, site in SITES.items():
    time.sleep(1)
    try:
        ips = [rr.to_text() for rr in resolver.resolve(site, "A")]
    except Exception:
        ips = []
    networks = []
    for ip in ips[:2]:  # two addresses is enough
        info = network_of(ip)
        if info and info not in networks:
            networks.append(info)
    for n in networks:
        n["provider"] = PROVIDERS.get(n["asn"], "other")
    results[service] = {"site": site, "networks": networks}

    print(f"\n== {service} ({site})")
    if not networks:
        print("  no answer")
    for n in networks:
        print(f"  {n['provider']:<12} AS{n['asn']} {n['asn_name']} (registered in {n['registered_in']})")

Path("data").mkdir(exist_ok=True)
Path("data/asn.json").write_text(json.dumps(results, indent=2))
print("\nSaved results to data/asn.json (no IP addresses in it)")
