"use client"; // this part runs in the visitor's browser, so it can react to clicks

import { useEffect, useRef, useState } from "react";

const NOT_A_COMPANY = ["Unknown", "No CDN seen", "Own datacenter"];

// ---------- Small helpers ----------

// Mixes a number into a "random" one from 0 to 1. The same number always
// gives the same answer, so the city looks the same on every visit.
function mix(number) {
  let n = Math.imul(number + 1, 2654435761);
  n = Math.imul(n ^ (n >>> 15), 2246822519);
  return ((n ^ (n >>> 13)) >>> 0) / 4294967296;
}

// ["AWS", "Akamai"] becomes "AWS and Akamai"
function joinNames(names) {
  if (names.length < 2) return names.join("");
  return `${names.slice(0, -1).join(", ")} and ${names.at(-1)}`;
}

function describe({ company, confidence }) {
  if (company === "Unknown") return "unknown";
  if (company === "No CDN seen") return "no CDN seen";
  const label = company === "Own datacenter" ? "own datacenter" : company;
  return `${label} (${confidence} confidence)`;
}

// Count how many services depend on each company, biggest first.
function rankCompanies(services) {
  const counts = {};
  for (const { front, back } of services) {
    for (const company of new Set([front.company, back.company])) {
      if (!NOT_A_COMPANY.includes(company)) counts[company] = (counts[company] ?? 0) + 1;
    }
  }
  return Object.entries(counts).sort((a, b) => b[1] - a[1]);
}

// The four biggest clouds float on top, the rest spread out below them.
function placeClouds(ranked) {
  const top = [[36, 33], [62, 30], [84, 27], [14, 35]];
  const low = [];
  ranked.slice(4).forEach((cloud, i) => (i % 2 ? low.unshift(cloud) : low.push(cloud)));
  return [
    ...ranked.slice(0, 4).map(([name, count], i) => ({ name, count, x: top[i][0], y: top[i][1] })),
    ...low.map(([name, count], i) => ({
      name, count, x: ((i + 0.5) / low.length) * 100, y: [80, 76, 83][i % 3],
    })),
  ];
}

// ---------- The heading ----------

const STAR = "M12 1l3 7.6 8.2.6-6.3 5.2 2.1 8L12 18l-7 4.4 2.1-8L.8 9.2 9 8.6z";
const TILT = [-4, 3, -2, 4, -3, 3, -3, 4, -2, 3, -4];
const DROP = [0, 1, 3, -1, 1, 3, 0, 2, -1, 2, 0];

function Heading() {
  return (
    <h1 aria-label="cloudshadow">
      {[..."cloudshadow"].map((letter, i) => (
        <span key={i} style={{ transform: `translateY(${DROP[i]}%) rotate(${TILT[i]}deg)` }}>{letter}</span>
      ))}
      <svg viewBox="0 0 24 24"><path d={STAR} /></svg>
      <svg viewBox="0 0 24 24"><path d={STAR} /></svg>
    </h1>
  );
}

// ---------- One cloud ----------

const PUFF = "M26 92C8 92 2 80 4 69 6 57 17 51 28 53 28 36 42 26 57 30 65 12 84 4 103 9 119 13 129 24 131 38 146 32 163 39 167 54 184 52 197 61 197 75 197 86 188 92 176 92Z";

function Cloud({ cloud, index, isDown, isLive, onClick }) {
  return (
    <button
      type="button"
      className="cloud"
      aria-pressed={isDown}
      onClick={onClick}
      style={{
        left: `${cloud.x}%`,
        top: `${cloud.y}%`,
        width: Math.round(126 + 20 * Math.sqrt(cloud.count - 1)),
        fontSize: cloud.count > 5 ? 26 : 17,
        animationDelay: `${-index * 1.7}s`,
      }}
    >
      <svg viewBox="0 0 200 98" aria-hidden="true">
        <path d={PUFF} transform="translate(3 6)" />
        <path d={PUFF} />
      </svg>
      <span>{cloud.name}{isLive && <small>real outage</small>}</span>
    </button>
  );
}

// ---------- One building ----------

const STREET = 330; // height of the drawing
const WIDTH = 58; // width of a building
const STEP = 64; // distance from one building to the next

function Roof({ kind, x, y }) {
  const middle = x + WIDTH / 2;
  const shapes = [
    `M${x + 9} ${y + 1}a20 21 0 0 1 40 0ZM${middle - 1.5} ${y - 38}h3v20h-3Z`, // dome
    `M${x + 13} ${y + 1}v-10h30v10ZM${x + 16} ${y - 9}v-19h24v19Z`, // water tank
    `M${middle + 8} ${y + 1}v-40h3v40ZM${middle} ${y - 30}h19v3h-19ZM${middle + 3} ${y - 21}h13v3h-13Z`, // antenna
    `M${x + 10} ${y + 1}v-16h38v16Z`, // block
    "", // flat
  ];
  return <path className="wall" d={shapes[kind]} />;
}

function Building({ service, number, x, isDark, isPicked, onPick }) {
  const { name } = service;
  const height = Math.round(Math.max(190 + mix(number) * 85, name.length * 10 + 90));
  const y = STREET - height;

  // Windows: three groups that go dark one after another, and some always unlit.
  const lit = ["", "", ""];
  let unlit = "";
  let count = number * 100;
  for (let row = y + 12; row < STREET - 30 - name.length * 9.6; row += 17) {
    for (const column of [x + 7, x + 24, x + WIDTH - 17]) {
      const chance = mix(count++);
      const pane = `M${column} ${row}h9v10h-9Z`;
      if (chance > 0.2) lit[Math.floor(chance * 30) % 3] += pane;
      else unlit += pane;
    }
  }

  return (
    <g
      className={`building ${isDark ? "dark" : ""} ${isPicked ? "picked" : ""}`}
      style={{ "--wall": number % 2 ? "#8a4f8f" : "#7a4585" }}
      role="button"
      tabIndex={0}
      aria-label={name}
      aria-pressed={isPicked}
      onClick={onPick}
      onKeyDown={(event) => {
        if (event.key !== "Enter" && event.key !== " ") return;
        event.preventDefault();
        onPick();
      }}
    >
      <Roof kind={number % 5} x={x} y={y} />
      <rect className="wall" x={x} y={y} width={WIDTH} height={height} />
      <rect x={x + WIDTH - 6} y={y} width="6" height={height} fillOpacity="0.16" />
      {lit.map((d, i) => (
        <path key={i} className="lit" d={d} style={{ transitionDelay: `${i * 0.18}s` }} />
      ))}
      <path className="unlit" d={unlit} />
      <text transform={`translate(${x + WIDTH / 2 + 7} ${STREET - 14}) rotate(-90)`}>{name}</text>
      <rect className="edge" x={x + 1.5} y={y + 1.5} width={WIDTH - 3} height={height} />
    </g>
  );
}

// The pale row of buildings far away
function farAway() {
  let line = "M0 300";
  for (let i = 0; i < 60; i++) {
    const y = Math.round(20 + mix(i + 9000) * 110);
    line += `L${i * 40} ${y}L${i * 40 + 40} ${y}`;
  }
  return `${line}L2400 300Z`;
}

// ---------- Moving along the street ----------

function useStreet() {
  const street = useRef(null);
  const far = useRef(null);
  const wasDragged = useRef(false);
  const [atStart, setAtStart] = useState(true);
  const [atEnd, setAtEnd] = useState(false);

  useEffect(() => {
    const el = street.current;
    const scene = el.parentElement;
    let grab = null; // where the mouse took hold of the street

    function onScroll() {
      setAtStart(el.scrollLeft < 4);
      setAtEnd(el.scrollLeft > el.scrollWidth - el.clientWidth - 4);
      far.current.style.transform = `translateX(${-Math.min(el.scrollLeft * 0.12, 400)}px)`;
    }
    // Turn the mouse wheel into sideways movement.
    function onWheel(event) {
      const pageScrolls = document.documentElement.scrollHeight > window.innerHeight + 2;
      if (event.ctrlKey || pageScrolls || Math.abs(event.deltaX) > Math.abs(event.deltaY)) return;
      event.preventDefault();
      el.scrollLeft += event.deltaY * (event.deltaMode ? 30 : 1);
    }
    function onDown(event) {
      wasDragged.current = false;
      if (event.pointerType === "mouse" && event.button === 0) {
        grab = { x: event.clientX, left: el.scrollLeft };
      }
    }
    function onMove(event) {
      if (!grab) return;
      if (Math.abs(event.clientX - grab.x) > 5) {
        wasDragged.current = true;
        el.classList.add("dragging");
      }
      if (wasDragged.current) el.scrollLeft = grab.left - (event.clientX - grab.x);
    }
    function onUp() {
      grab = null;
      el.classList.remove("dragging");
      setTimeout(() => { wasDragged.current = false; }); // after the click event has passed
    }

    onScroll();
    el.addEventListener("scroll", onScroll, { passive: true });
    el.addEventListener("pointerdown", onDown);
    scene.addEventListener("wheel", onWheel, { passive: false });
    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", onUp);
    window.addEventListener("resize", onScroll);
    return () => {
      el.removeEventListener("scroll", onScroll);
      el.removeEventListener("pointerdown", onDown);
      scene.removeEventListener("wheel", onWheel);
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerup", onUp);
      window.removeEventListener("resize", onScroll);
    };
  }, []);

  function move(direction) {
    const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    street.current.scrollBy({
      left: direction * street.current.clientWidth * 0.7,
      behavior: calm ? "auto" : "smooth",
    });
  }
  return { street, far, wasDragged, atStart, atEnd, move };
}

// ---------- Real outages ----------

// Ask our own /status page now, and again every 5 minutes.
function useLiveStatus(onOutage) {
  const [live, setLive] = useState(null); // null means "not checked yet"
  const known = useRef([]); // outages that already turned their cloud grey
  const tell = useRef(onOutage);

  useEffect(() => { tell.current = onOutage; });
  useEffect(() => {
    async function check() {
      try {
        const answer = await fetch(`/status${window.location.search}`);
        if (!answer.ok) throw new Error(`status ${answer.status}`);
        const news = await answer.json();
        setLive(news);
        const companies = news.outages.map((outage) => outage.company);
        const fresh = companies.filter((company) => !known.current.includes(company));
        const over = known.current.filter((company) => !companies.includes(company) && !news.failed.includes(company));
        known.current = [...known.current.filter((company) => !over.includes(company)), ...fresh];
        if (fresh.length > 0 || over.length > 0) tell.current(fresh, over);
      } catch {
        setLive({ broken: true });
      }
    }
    check();
    const timer = setInterval(check, 5 * 60 * 1000);
    return () => clearInterval(timer);
  }, []);
  return live;
}

function LiveNews({ live }) {
  if (!live) return <p>Checking for real outages...</p>;
  if (live.broken) return <p>The live check isn&apos;t working right now.</p>;
  const time = new Date(live.checkedAt).toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit" });
  return (
    <>
      {live.outages.map(({ company, problem }) => (
        <p key={company}><strong>Real outage at {company}:</strong> {problem}</p>
      ))}
      {live.outages.length === 0 && live.checked.length > 0 && (
        <p>{joinNames(live.checked)} report no big outage for India ({time}).</p>
      )}
      {live.failed.length > 0 && <p>Couldn&apos;t check {joinNames(live.failed)}.</p>}
    </>
  );
}

// ---------- The whole page ----------

export default function Skyline({ services, day }) {
  const [down, setDown] = useState([]); // names of the clouds that are switched off
  const [picked, setPicked] = useState(null); // name of the building that was clicked
  const { street, far, wasDragged, atStart, atEnd, move } = useStreet();

  // A new real outage turns its cloud grey. When it's over, the cloud comes back.
  const live = useLiveStatus((fresh, over) => {
    setDown((names) => [...new Set([...names, ...fresh])].filter((name) => !over.includes(name)));
  });
  const liveNames = live?.outages?.map((outage) => outage.company) ?? [];

  const clouds = placeClouds(rankCompanies(services));
  const isDark = ({ front, back }) => down.includes(front.company) || down.includes(back.company);
  const darkCount = services.filter(isDark).length;
  const pickedService = services.find((service) => service.name === picked);

  const sectors = [...new Set(services.map((service) => service.sector))];
  const numbered = services.map((service, i) => ({ service, number: i + 1 }));

  function toggleCloud(name) {
    setDown(down.includes(name) ? down.filter((other) => other !== name) : [...down, name]);
  }
  function pickBuilding(name) {
    if (wasDragged.current) return; // this was a drag, not a click
    setPicked(picked === name ? null : name);
  }

  return (
    <main className="scene">
      <div className="sun" />
      <svg ref={far} className="far" viewBox="0 0 2400 300" preserveAspectRatio="none" aria-hidden="true">
        <path d={farAway()} />
      </svg>

      <Heading />

      <div className="info" aria-live="polite">
        <p>
          {down.length > 0
            ? `${joinNames(down)} down: ${darkCount} of ${services.length} buildings could go dark.`
            : "Click a cloud to switch it off."}
        </p>
        {pickedService && (
          <p>
            {pickedService.name}: front door {describe(pickedService.front)}, backend {describe(pickedService.back)}.
          </p>
        )}
        {!pickedService && down.length === 0 && <p>Click a building to see what it runs on.</p>}
        <p>Best guesses from public clues. Last scan: {day}.</p>
      </div>
      <div className="side">
        <button type="button" className="reset" disabled={down.length === 0} onClick={() => setDown([])}>
          Turn everything back on
        </button>
        <LiveNews live={live} />
      </div>

      <div className="sky">
        <div className="drift">
          {clouds.map((cloud, i) => (
            <Cloud
              key={cloud.name}
              cloud={cloud}
              index={i}
              isDown={down.includes(cloud.name)}
              isLive={liveNames.includes(cloud.name)}
              onClick={() => toggleCloud(cloud.name)}
            />
          ))}
        </div>
      </div>

      <button type="button" className="go left" aria-label="Scroll left" disabled={atStart} onClick={() => move(-1)}>
        <svg viewBox="0 0 24 24"><path d="M15 4 7 12l8 8" /></svg>
      </button>
      <button type="button" className="go right" aria-label="Scroll right" disabled={atEnd} onClick={() => move(1)}>
        <svg viewBox="0 0 24 24"><path d="m9 4 8 8-8 8" /></svg>
      </button>

      <div className="street" ref={street} tabIndex={0} role="region" aria-label="Street of services, scrolls sideways">
        {sectors.map((sector) => {
          const list = numbered.filter(({ service }) => service.sector === sector);
          const dark = list.filter(({ service }) => isDark(service)).length;
          const width = Math.max(list.length * STEP + 44, 190);
          return (
            <section className="district" key={sector}>
              <svg viewBox={`0 0 ${width} ${STREET}`}>
                {list.map(({ service, number }, i) => (
                  <Building
                    key={service.name}
                    service={service}
                    number={number}
                    x={22 + i * STEP}
                    isDark={isDark(service)}
                    isPicked={picked === service.name}
                    onPick={() => pickBuilding(service.name)}
                  />
                ))}
              </svg>
              <h2>
                <span>{sector} {down.length > 0 && <i>{dark} of {list.length} dark</i>}</span>
              </h2>
            </section>
          );
        })}
      </div>
    </main>
  );
}
