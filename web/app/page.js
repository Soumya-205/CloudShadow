import { readdirSync, readFileSync } from "node:fs";
import path from "node:path";

// Find the newest scan file in the history folder and open it.
function loadNewestScan() {
  const folder = path.join(process.cwd(), "..", "history");
  const files = readdirSync(folder).filter((name) => name.startsWith("scan-"));
  const newest = files.sort().at(-1);
  return JSON.parse(readFileSync(path.join(folder, newest), "utf8"));
}

// Put the services into groups: { Airlines: [...], Banks: [...] }
function groupBySector(services) {
  const groups = {};
  for (const [name, result] of Object.entries(services)) {
    groups[result.sector] ??= [];
    groups[result.sector].push({ name, ...result });
  }
  return groups;
}

// Find the backend company used by the most services.
function biggestBackend(services) {
  const counts = {};
  for (const { backend } of Object.values(services)) {
    if (["Unknown", "Own datacenter"].includes(backend.provider)) continue;
    counts[backend.provider] = (counts[backend.provider] ?? 0) + 1;
  }
  return Object.entries(counts).sort((a, b) => b[1] - a[1])[0];
}

// One provider name with its confidence underneath.
function Guess({ provider, confidence }) {
  if (provider === "Unknown") return <span className="unknown">Unknown</span>;
  return (
    <>
      {provider}
      <span className={`confidence ${confidence.toLowerCase()}`}>{confidence}</span>
    </>
  );
}

export default function Home() {
  const scan = loadNewestScan();
  const groups = groupBySector(scan.services);
  const total = Object.keys(scan.services).length;
  const [provider, count] = biggestBackend(scan.services);
  const day = new Date(scan.date).toLocaleDateString("en-IN", {
    day: "numeric", month: "long", year: "numeric", timeZone: "UTC",
  });

  return (
    <main>
      <p className="brand">CloudShadow</p>
      <h1>{count} of {total} everyday Indian services seem to run on {provider}</h1>
      <p className="intro">
        When a cloud company has an outage, the services that depend on it can
        go down too. This page shows our best guess for each service, based on
        public clues only. Last scan: {day}.
      </p>

      <dl>
        <dt>Front door</dt>
        <dd>The company whose network visitors reach first. No CDN seen means we found none.</dd>
        <dt>Backend</dt>
        <dd>Where the service itself seems to run.</dd>
        <dt>Confidence</dt>
        <dd>How strong the clues are. Low means treat it as a hint.</dd>
      </dl>

      {Object.entries(groups).map(([sector, services]) => (
        <section key={sector}>
          <h2>{sector}</h2>
          <table>
            <thead>
              <tr><th>Service</th><th>Front door</th><th>Backend</th></tr>
            </thead>
            <tbody>
              {services.map((service) => (
                <tr key={service.name}>
                  <th scope="row">{service.name}</th>
                  <td><Guess {...service.front_door} /></td>
                  <td><Guess {...service.backend} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      ))}
    </main>
  );
}