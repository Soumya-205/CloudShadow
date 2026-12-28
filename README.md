# CloudShadow

**Which cloud companies do India's everyday digital services depend on, and what goes dark if one of them fails?**

### [Open the live site](https://cloudshadow.vercel.app/)

[![The CloudShadow skyline with AWS switched off](images/skyline.png)](https://cloudshadow.vercel.app/)

Every building is a service people in India use, such as IndiGo, SBI, PhonePe or DigiLocker. Every cloud is a company that helps run them, such as AWS, Akamai or Azure. Click a cloud to switch it off, and the buildings that depend on it go dark.

## Why I built it

On 13 and 14 December 2026, an Azure Storage outage [hit IndiGo's reservation and check-in systems](https://www.techrepublic.com/article/news-microsoft-azure-storage-outage-indigo/), and 287 flights were cancelled. Passengers had no easy way to know that their airline depended on a cloud company. CloudShadow tries to make these hidden links visible.

## What it does

- **Maps 50 services** in 8 sectors: airlines, banks, payments, travel, government, finance, telecom and health.
- **What-if simulator:** switch off one or more cloud companies and see which services could be affected.
- **Live outage mode:** checks the official status pages of AWS, Akamai, Cloudflare, Azure and Google Cloud. If one reports a major problem that could reach India, its cloud turns grey by itself.
- **Confidence levels:** every guess is marked high, medium or low, and the site says "unknown" when there isn't enough evidence.
- **Weekly updates:** a new scan runs every Monday, and the site rebuilds itself with the results.

## What the scan of 28 December 2026 found

| | Services (of 50) |
|---|---|
| Seem to run on AWS | 21 |
| Use Akamai as their front door | 17 |
| Seem to run in their own datacenter | 9 |
| Backend could not be found | 12 |

If AWS went down, 22 of the 50 services could be affected, including 4 of the 5 airlines.

## How it works

```mermaid
flowchart LR
    A[services.csv<br>50 services] --> B[scan.py<br>every Monday on GitHub Actions]
    B --> C[history/<br>one JSON file per scan]
    C --> D[Next.js site<br>on Vercel]
    E[Cloud status pages] --> D
```

For each service, the scanner makes two guesses:

- **Front door:** the company whose network visitors reach first, usually a CDN.
- **Backend:** where the service itself seems to run.

It collects small clues and adds up points for each one:

| Clue | Example |
|---|---|
| DNS names | The website's name points to `edgekey.net`, which belongs to Akamai |
| Network owner | The website's address is on Amazon's network |
| Page headers and cookie names | A `cf-ray` header means Cloudflare |
| Public certificate logs | Many certificates issued by Amazon suggest AWS |

High confidence needs direct proof. Hints alone never get past medium.

## Rules I follow

- **Public information only:** DNS, network owners, certificate logs, and one normal visit to each homepage.
- **No port scanning** and no attempts to get past any protection.
- **Slow on purpose**, with a pause between lookups.
- **No IP addresses** are saved or published, and only the names of cookies are looked at, never their values.

## Limits

- These are best guesses, not confirmed facts, and none of the companies has verified them.
- The scanner only sees what a service's public website shows. Internal systems can run somewhere else: IndiGo's website points to AWS, but the December outage showed that its check-in depends on Azure. The map doesn't show that link yet.
- A CDN can hide what is behind it, so 12 backends are still unknown.
- The simulator shows what *could* be affected. Real outages often hit only one region or product, and a service may have a backup.
- Live outage mode only knows what the cloud companies report themselves.

## Run it yourself

You need [Python](https://www.python.org/) 3.10 or newer and [Node.js](https://nodejs.org/) 20.9 or newer.

**Scanner** (takes about 20 to 35 minutes):

```
git clone https://github.com/Soumya-205/CloudShadow.git
cd CloudShadow
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python scanners\scan.py
python scanners\save_scan.py
```

On Mac or Linux, use `source .venv/bin/activate` and forward slashes. `save_scan.py` puts all the scans in a small SQLite database and prints a summary.

**Website:**

```
cd web
npm install
npm run dev
```

Then open http://localhost:3000.

## Project files

| Path | What it is |
|---|---|
| `services.csv` | The list of services |
| `scanners/scan.py` | The scanner |
| `scanners/save_scan.py` | Loads scans into a database and counts them by sector |
| `history/` | The result of every weekly scan |
| `web/` | The website |
| `.github/workflows/weekly-scan.yml` | The Monday schedule |
| `Findings.md` | Notes from the first test on 10 services |

## What's next

- Add dependencies confirmed by news reports, starting with IndiGo and Azure
- Shareable cards for each cloud company
- A machine learning model for backends hidden behind a CDN

## Built with

Python, GitHub Actions, SQLite, Next.js, React and Vercel.
