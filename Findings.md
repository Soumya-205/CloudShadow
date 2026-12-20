# CloudShadow: first signal check (10 Indian services)

**Checked:** 18 to 20 December 2026 · **Method:** passive only · **Status:** pilot, not yet a product

## Why this check

Before building CloudShadow, we wanted to know: how much can public, passive lookups reveal about which cloud or CDN provider an Indian service depends on? We checked 10 services by hand with four small scripts (in `scanners/`).

## What we looked at

| Check | Script | What it reveals |
|---|---|---|
| DNS names (CNAME, NS, MX) | `dns_check.py` | Which CDN the website points to, who runs DNS, who handles email |
| Network owner (ASN) | `asn_check.py` | Which company's network actually serves the website |
| HTTP headers and cookie names | `header_check.py` | CDN fingerprints, and sometimes the backend behind it |
| Certificate transparency logs | `ct_check.py` | Subdomains, and certificate issuers that only work on one cloud |

**Rules we followed:** one request every 1 to 5 seconds, one homepage load per site, no port scanning, an honest User-Agent, and cookie names only (never values). No IP addresses are stored in this repo. Results are shown only at provider level.

## Results per service

Strength: **Strong** = a direct fingerprint, or two independent clues agree. **Medium** = one good clue. **Weak** = a hint only.

| Service | Website edge (CDN) | Backend clue | Backend strength | DNS run by | Email | Masked? |
|---|---|---|---|---|---|---|
| IndiGo | Akamai (Strong) | AWS: many Amazon-issued certificates, root domain on AWS network | Medium | Akamai | Cisco email security | Partly |
| Air India | Akamai (Strong) | AWS: Amazon-issued certificates | Medium | Akamai | Microsoft 365 | Partly |
| SBI | None (no CDN) | Own datacenter: SBI's own network, F5 firewall cookie | Strong | Akamai | Microsoft 365 | No |
| HDFC Bank | Cloudflare on old domain, AWS CloudFront on new `hdfc.bank.in` (Strong) | CloudFront can front any origin. A few Google Trust certificates (ambiguous). | Weak | Cloudflare | Microsoft 365 | Mostly |
| ICICI Bank | Akamai on `www` (Strong) | Net banking subdomain on ICICI's own network | Medium | ICICI's own + Akamai | Microsoft 365 | Mostly |
| PhonePe | Cloudflare (Strong) | AWS: DNS on Route 53, root domain on AWS network, some Amazon certificates | Medium | AWS Route 53 | Google Workspace | Partly |
| Paytm | Cloudflare (Strong) | AWS: about 90 Amazon-issued certificates, DNS on Route 53 | Medium to strong | AWS Route 53 | Google Workspace | Partly |
| IRCTC | Akamai (Strong) | Mixed: root domain on CRIS (Railways) own network, plus a few Amazon certificates | Medium | Akamai | Self-hosted | Partly |
| DigiLocker | AWS CloudFront (Strong) | AWS: root domain on AWS network | Medium to strong | NIC (Government) | Government mail | No |
| NPCI | Akamai (Strong) | None found | None | Akamai | Self-hosted | Yes |

## How strong was each kind of signal

| Signal | Edge (CDN) | Backend | Notes |
|---|---|---|---|
| CNAME names | Strong | Weak | Named the CDN for 8 of 10 sites |
| Network owner (ASN) | Strong | Weak | Changes with where you scan from (see lessons) |
| Nameservers (NS) | n/a | Weak | Route 53 is a hint toward AWS, not proof |
| HTTP headers | Strong | Rare | 3 of 10 sites (all Akamai) timed out on a script request |
| Cookie names | Medium | Strong when present | Only SBI showed a backend cookie |
| Certificate issuers | n/a | **Best backend clue** | Amazon certificates found for 6 of 10 services |
| MX / TXT records | n/a | None | Shows email and SaaS tools, not website hosting |

## Lessons for building the real scanner

1. **CDNs hide the backend.** 9 of 10 websites sit behind a CDN. Edge providers are easy to name. Backends usually need several weak clues combined, which is the job of the planned classifier.
2. **Scan from one fixed place.** Akamai places servers inside Indian internet providers, so the same site showed a different network depending on who was asking. A local resolver also returned an old nameserver answer for IndiGo. The scheduled scanner should always use the same public resolver and location.
3. **Follow redirects to the final domain.** HDFC and ICICI now redirect to new `.bank.in` domains, and HDFC's new domain uses a different CDN than its old one.
4. **Names beat network numbers for CDNs.** If the CNAME says `akamai`, `cloudflare` or `cloudfront`, trust that over the ASN.
5. **crt.sh is slow.** About 1 in 4 queries timed out. The scanner needs retries and caching.
6. **Bot protection limits header checks.** Akamai sites stalled non-browser requests. Those services will rely more on DNS and certificate clues.

## Concentration snapshot (edge only)

- Akamai fronts 5 of 10 (IndiGo, Air India, ICICI, IRCTC, NPCI)
- Cloudflare fronts 2 to 3 (PhonePe, Paytm, HDFC's old domain)
- AWS CloudFront fronts 2 (DigiLocker, HDFC's new domain)
- AWS backend clues appear for 6 of 10

This describes shared dependencies, not risk. Every provider listed runs large, redundant networks, and many companies use more than one.

## Disclaimer

These are inferences from public data collected on the dates above. They may be incomplete or out of date, and they do not describe any company's internal setup, disaster recovery or security. Corrections are welcome.

## Next

- Turn the four scripts into one scheduled scanner that writes to a database
- Add providers' published IP ranges as a second check on the ASN result
- Start the rule-based baseline: combine clues into one provider guess with a confidence label