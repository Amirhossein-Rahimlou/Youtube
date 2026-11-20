// Design systems, one per channel (docs/15 section 3: no shared template across channels). prepare_film.mjs
// writes theme.gen.ts from channels/<channel>/channel.yaml `theme`; "ledger" = Priced In, "casefile" = Minute Zero.
// Every visual value comes from here; review/design_lint.py
// fails the build if a component uses a raw hex color, a font outside FONTS, or rounded "app card" corners.
import "@fontsource/fraunces/700.css";
import "@fontsource/fraunces/900.css";
import "@fontsource/fraunces/700-italic.css";
import "@fontsource/fraunces/900-italic.css";
import "@fontsource/inter-tight/500.css";
import "@fontsource/inter-tight/700.css";
import "@fontsource/inter-tight/800.css";
import "@fontsource/inter-tight/900.css";
import "@fontsource/inter-tight/900-italic.css";
import "@fontsource/jetbrains-mono/500.css";
import "@fontsource/jetbrains-mono/800.css";
import "@fontsource/oswald/500.css";
import "@fontsource/oswald/700.css";
import "@fontsource/ibm-plex-sans/500.css";
import "@fontsource/ibm-plex-sans/700.css";
import "@fontsource/courier-prime/400.css";
import "@fontsource/courier-prime/700.css";
import { Easing } from "remotion";
import { THEME_NAME } from "./theme.gen";
import { LOOK } from "./look";

// "The Ledger" (Priced In): newsprint paper vs. ink-black stage, highlighter yellow, Fraunces serif.
const LEDGER = {
  brand: ["PRICED", "in"],  // end-card wordmark: [main, accent]
  italic: "italic" as "italic" | "normal",  // display accent style
  color: {
    ink: "#0d0d0b",        // night / dramatic scenes
    ink2: "#1b1a16",
    paper: "#efe8d8",      // newsprint / document scenes
    paper2: "#e2d8c3",
    rule: "#c9bea6",
    text: "#f4efe3",       // text on ink
    textInk: "#15140f",    // text on paper
    muted: "#9a9484",
    mutedInk: "#6d665a",
    marker: "#ffd43b",     // signature highlighter
    red: "#e2412b",        // loss, debt, alerts
    police: "#3f7fe0",     // guards and police in reconstructions
    green: "#2e9e62",      // gains (sparingly)
    shadow: "rgba(0,0,0,0.55)",
    print: "#fbfaf6",       // photo print border
    flash: "#fff8e6",       // flash transition
  },
  // Thumbnail palette (docs/13): saturated backgrounds that are not YouTube's own red/white/black,
  // so the card separates from the feed. Text stays marker yellow / paper white with a thick ink stroke.
  thumb: {
    teal: ["#0f6e6a", "#06302f"],    // [center, edge] radial background
    navy: ["#1d3d7a", "#08142c"],
    orange: ["#d8641c", "#3a1406"],
    purple: ["#5b2a86", "#160a26"],
    stroke: "#0d0d0b",
    glowGood: "rgba(80,255,190,0.55)",
    glowBad: "rgba(255,120,60,0.55)",
    crack: "#0d0d0b",
    crackEdge: "rgba(255,255,255,0.55)",
    arrow: "#ff5a36",
    up: "#3ddc84",
  },
  font: {
    display: "Fraunces, serif",          // headlines, big statements
    label: "'Inter Tight', sans-serif",  // labels, kickers, tags
    mono: "'JetBrains Mono', monospace", // numbers, tickers, documents
    thumb: "'Inter Tight', sans-serif",  // thumbnails: weight 900, caps
  },
};

// "Case File" (Minute Zero): cold night-blue stage, manila case-file paper, evidence-tape amber, police red,
// condensed Oswald headlines, typewriter Courier Prime for times and documents, IBM Plex Sans labels.
const CASEFILE: typeof LEDGER = {
  brand: ["MINUTE", "ZERO"],
  italic: "normal",
  color: {
    ink: "#0a0e13",        // night stage
    ink2: "#161d26",
    paper: "#e4d8bb",      // manila case file
    paper2: "#d3c39f",
    rule: "#b4a37c",
    text: "#edf1f5",
    textInk: "#17140e",
    muted: "#8796a6",
    mutedInk: "#6a5e48",
    marker: "#ffab1f",     // evidence-tape amber (signature)
    red: "#d42a3c",        // police red: deaths, alarms, the moment it goes wrong
    police: "#4f8dff",     // guards and police in 3D reconstructions
    green: "#3fbf86",
    shadow: "rgba(0,0,0,0.6)",
    print: "#f3efe4",
    flash: "#e8f2ff",
  },
  thumb: {
    teal: ["#16505e", "#04141a"],
    navy: ["#1a2c4a", "#05080f"],
    orange: ["#b8560f", "#2a0e03"],
    purple: ["#3d2a5c", "#0d0716"],
    stroke: "#05070a",
    glowGood: "rgba(120,220,255,0.5)",
    glowBad: "rgba(255,150,40,0.6)",
    crack: "#05070a",
    crackEdge: "rgba(255,255,255,0.5)",
    arrow: "#ffab1f",
    up: "#3fbf86",
  },
  font: {
    display: "Oswald, sans-serif",          // condensed caps headlines
    label: "'IBM Plex Sans', sans-serif",   // labels, kickers
    mono: "'Courier Prime', monospace",     // clock, timestamps, case documents
    thumb: "Oswald, sans-serif",            // thumbnails: weight 700, caps
  },
};

const THEMES = { ledger: LEDGER, casefile: CASEFILE };
const T = THEMES[THEME_NAME as keyof typeof THEMES] || LEDGER;
export const THEME = THEME_NAME;

// Look overrides (look.ts): the accent and the paper stock change per video; the rest of the palette is the brand.
const ACCENTS: Record<string, string> = { cyan: "#4fd1e8", orange: "#ff8a3d", lime: "#c8f169" };
const PAPERS: Record<string, { paper: string; paper2: string; rule: string }> = {
  slate: { paper: "#e3e6e8", paper2: "#d3d8dc", rule: "#b3bbc1" },
  kraft: { paper: "#dcc6a0", paper2: "#cdb48a", rule: "#a88d62" },
};
export const COLOR = { ...T.color, ...(ACCENTS[LOOK.accent] ? { marker: ACCENTS[LOOK.accent] } : {}), ...(PAPERS[LOOK.paper] || {}) };
export { LOOK };
export const THUMB = T.thumb;
export const FONT = T.font;
export const BRAND = T.brand;
export const ACCENT_STYLE = T.italic;

export const EASE = {
  out: Easing.bezier(0.16, 1, 0.3, 1),     // fast in, soft land (most entrances)
  inOut: Easing.bezier(0.65, 0, 0.35, 1),  // camera moves
  snap: Easing.bezier(0.7, 0, 0.2, 1.4),   // overshoot for slams
};

export const W = 1920;
export const H = 1080;
