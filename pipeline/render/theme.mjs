// Channel design system (docs/15 section 3: no shared template across channels).
// Reads channels/<channel>/channel.yaml `theme` for a video folder videos/<channel>/<id> and writes
// src/film/theme.gen.ts, which src/film/tokens.ts reads. Called by prepare_film.mjs and thumb_props.mjs.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));

export function applyTheme(videoDir) {
  // videos/<channel>/<id>, or videos/<channel>/shorts/<id> for a Short (docs/22)
  const parent = path.dirname(path.resolve(videoDir));
  const channel = path.basename(parent) === "shorts" ? path.basename(path.dirname(parent)) : path.basename(parent);
  const cy = path.join(here, "../../channels", channel, "channel.yaml");
  const theme = (fs.existsSync(cy) && (fs.readFileSync(cy, "utf8").match(/^theme:\s*([a-z]+)/m) || [])[1]) || "ledger";
  // Per-video look (docs/10 section 5c): shots.json "look" picks a variant per slot, so two videos of one channel
  // share the brand but not the same face. Missing slots keep the defaults (src/film/look.ts LOOK_DEFAULT).
  const sj = path.join(path.resolve(videoDir), "shots.json");
  const look = fs.existsSync(sj) ? JSON.parse(fs.readFileSync(sj, "utf8")).look || {} : {};
  fs.writeFileSync(path.join(here, "src/film/theme.gen.ts"),
    `// Written by prepare_film.mjs from channels/<channel>/channel.yaml \`theme\` and shots.json \`look\`. Default: Priced In.\n` +
    `export const THEME_NAME: string = "${theme}";\nexport const LOOK_SET: Record<string, string> = ${JSON.stringify(look)};\n`);
  return theme;
}
