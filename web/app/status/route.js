// Asks the cloud companies' public status pages if something big is broken.
// The answer is saved for 5 minutes, so many visitors cause only one check.

const GOOGLE_PLACES = ["global", "asia-south1", "asia-south2"]; // Mumbai and Delhi
const INDIA = /india|mumbai|hyderabad|delhi|pune|chennai/i;

// Load one status page. Give up after 8 seconds.
async function load(url) {
  const answer = await fetch(url, { cache: "no-store", signal: AbortSignal.timeout(8000) });
  if (!answer.ok) throw new Error(`${url} answered ${answer.status}`);
  return answer;
}

// Each check returns the titles of big problems that could reach India.

async function checkAws() {
  const answer = await load("https://health.aws.amazon.com/public/currentevents");
  // AWS sends this file in an unusual text format (UTF-16).
  const events = JSON.parse(new TextDecoder("utf-16be").decode(await answer.arrayBuffer()));
  return events
    .filter((event) => {
      // The numbers go from 0 (fine) to 3 (not working).
      const inIndia = event.arn.includes(":ap-south-") && Number(event.status) >= 2;
      const cloudFront = Number(event.impacted_services?.cloudfront?.current ?? 0) >= 2;
      return inIndia || cloudFront;
    })
    .map((event) => `${event.service_name}: ${event.summary}`);
}

async function checkGoogle() {
  const answer = await load("https://status.cloud.google.com/incidents.json");
  return (await answer.json())
    .filter((incident) => !incident.end)
    .filter((incident) => ["SERVICE_DISRUPTION", "SERVICE_OUTAGE"].includes(incident.status_impact))
    .filter((incident) =>
      incident.currently_affected_locations.some(({ id }) => GOOGLE_PLACES.includes(id)))
    .map((incident) => incident.external_desc);
}

// Azure lists only big problems here, and the list is normally empty.
async function checkAzure() {
  const answer = await load("https://azure.status.microsoft/en-us/status/feed/");
  const items = (await answer.text()).match(/<item[\s>][\s\S]*?<\/item>/g) ?? [];
  return items
    .filter((item) => INDIA.test(item) || /global|worldwide|multiple regions|all regions/i.test(item))
    .map((item) => item.match(/<title>(?:<!\[CDATA\[)?([\s\S]*?)(?:\]\]>)?<\/title>/)?.[1] ?? "Problem reported")
    .map((title) => title.trim().replaceAll("&amp;", "&"));
}

// Cloudflare and Akamai use the same kind of status page.
async function checkStatuspage(site) {
  const answer = await load(`https://${site}/api/v2/incidents/unresolved.json`);
  return (await answer.json()).incidents
    .filter((incident) => ["major", "critical"].includes(incident.impact))
    .filter((incident) => {
      // Skip problems that are only in cities outside India, like "Lagos, Nigeria - (LOS)".
      const places = incident.components.map((component) => component.name);
      const onlyCities = places.length > 0 && places.every((place) => /\([A-Z]{3}\)$/.test(place));
      return !onlyCities || places.some((place) => INDIA.test(place));
    })
    .map((incident) => incident.name);
}

const CHECKS = {
  AWS: checkAws,
  Akamai: () => checkStatuspage("www.akamaistatus.com"),
  Cloudflare: () => checkStatuspage("www.cloudflarestatus.com"),
  Azure: checkAzure,
  "Google Cloud": checkGoogle,
};

export async function GET(request) {
  const names = Object.keys(CHECKS);
  const results = await Promise.allSettled(names.map((name) => CHECKS[name]()));

  const outages = []; // companies with a big problem
  const checked = []; // companies we could check
  const failed = []; // companies we could not check
  results.forEach((result, i) => {
    if (result.status === "rejected") {
      failed.push(names[i]);
      return;
    }
    checked.push(names[i]);
    if (result.value.length > 0) outages.push({ company: names[i], problem: result.value[0] });
  });

  // Only on your own computer: open localhost:3000/?test=AWS to see a pretend outage.
  const test = new URL(request.url).searchParams.get("test");
  if (process.env.NODE_ENV === "development" && test) {
    outages.push({ company: test, problem: "Pretend outage for testing" });
  }

  return Response.json(
    { checkedAt: new Date().toISOString(), outages, checked, failed },
    { headers: { "Cache-Control": "public, max-age=0, s-maxage=300, stale-while-revalidate=60" } },
  );
}
