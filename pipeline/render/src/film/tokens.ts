// Priced In design system ("The Ledger"). Every visual value comes from here; review/design_lint.py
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
import { Easing } from "remotion";

export const COLOR = {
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
  green: "#2e9e62",      // gains (sparingly)
  shadow: "rgba(0,0,0,0.55)",
  print: "#fbfaf6",       // photo print border
  flash: "#fff8e6",       // flash transition
};

// Thumbnail palette (docs/13): saturated backgrounds that are not YouTube's own red/white/black,
// so the card separates from the feed. Text stays marker yellow / paper white with a thick ink stroke.
export const THUMB = {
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
};

export const FONT = {
  display: "Fraunces, serif",          // headlines, big statements
  label: "'Inter Tight', sans-serif",  // labels, kickers, tags
  mono: "'JetBrains Mono', monospace", // numbers, tickers, documents
  thumb: "'Inter Tight', sans-serif",  // thumbnails: weight 900, caps
};

export const EASE = {
  out: Easing.bezier(0.16, 1, 0.3, 1),     // fast in, soft land (most entrances)
  inOut: Easing.bezier(0.65, 0, 0.35, 1),  // camera moves
  snap: Easing.bezier(0.7, 0, 0.2, 1.4),   // overshoot for slams
};

export const W = 1920;
export const H = 1080;
