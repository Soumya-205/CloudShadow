import json
import time
from pathlib import Path

import dns.resolver

SERVICES= {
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

def ask(name, record_type):
    time.sleep(1) #one question per second
    try:
        answer=dns.resolver.resolve(name, record_type)
    except (dns.resolver.NoAnswer, dns.resolver.NXDOMAIN, dns.resolver.NoNameservers):
        return [], []
    except dns.exception.Timeout:
        return ["(timeout)"], []
    cnames=[
        rr.target.to_text()
        for rrset in answer.response.answer
        if rrset.rdtype==dns.rdatatype.CNAME
        for rr in rrset
    ]
    return [rr.to_text() for rr in answer], cnames

results={}
for service, domain in SERVICES.items():
    website="www."+domain
    _, cname_chain=ask(website, "A")
    nameservers, _=ask(domain, "NS")
    mail, _=ask(domain, "MX")
    results[service]={
        "website": website,
        "cname_chain": cname_chain,
        "nameservers": sorted(nameservers),
        "mail": sorted(mail),
    }
    print(f"\n=={service} ({website})")
    print(" website points to:", "->".join(cname_chain) or "(no CNAME, direct address)")
    print(" DNS hosted by:   ", nameservers[0] if nameservers else "?")
    print(" email handled by: ", mail[0].split()[-1] if mail else "?")

Path("data").mkdir(exist_ok=True)
Path("data/dns.json").write_text(json.dumps(results, indent=2))
print("\nSaved full results to data/dns.json")