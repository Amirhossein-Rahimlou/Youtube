// Channel design system (docs/15 section 3: no shared template across channels).
// Reads channels/<channel>/channel.yaml `theme` for a video folder videos/<channel>/<id> and writes
// src/film/theme.gen.ts, which src/film/tokens.ts reads. Called by prepare_film.mjs and thumb_props.mjs.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));

export function applyTheme(videoDir) {
  const channel = path.basename(path.dirname(path.resolve(videoDir)));
  const cy = path.join(here, "../../channels", channel, "channel.yaml");
  const theme = (fs.existsSync(cy) && (fs.readFileSync(cy, "utf8").match(/^theme:\s*([a-z]+)/m) || [])[1]) || "ledger";
  fs.writeFileSync(path.join(here, "src/film/theme.gen.ts"),
    `// Written by prepare_film.mjs from channels/<channel>/channel.yaml \`theme\`. Default: Priced In.\nexport const THEME_NAME: string = "${theme}";\n`);
  return theme;
}
