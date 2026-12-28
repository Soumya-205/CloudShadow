import { readdirSync, readFileSync } from "node:fs";
import path from "node:path";
import Skyline from "./Skyline";

// Find the newest scan file in the history folder and open it.
function loadNewestScan() {
  const folder = path.join(process.cwd(), "..", "history");
  const files = readdirSync(folder).filter((name) => name.startsWith("scan-"));
  const newest = files.sort().at(-1);
  return JSON.parse(readFileSync(path.join(folder, newest), "utf8"));
}

// Some providers are parts of the same company, so they share one cloud.
const COMPANY = {
  "AWS CloudFront": "AWS",
  "Azure CDN": "Azure",
  "Tata CDN": "Tata",
  "Tata Comms": "Tata",
};

function simplify({ provider, confidence }) {
  return { company: COMPANY[provider] ?? provider, confidence: confidence.toLowerCase() };
}

export default function Home() {
  const scan = loadNewestScan();
  const services = Object.entries(scan.services).map(([name, result]) => ({
    name,
    sector: result.sector,
    front: simplify(result.front_door),
    back: simplify(result.backend),
  }));
  const day = new Date(scan.date).toLocaleDateString("en-IN", {
    day: "numeric", month: "long", year: "numeric", timeZone: "UTC",
  });
  return <Skyline services={services} day={day} />;
}