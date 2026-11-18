// Props for the Thumb composition from <videoDir>/publish.json "thumbnails" (docs/13): a list of variants
// {id, layout, bg, hero, rival, lines, arrow, photo}. "@id" images resolve through public/assets.lock.json.
// Usage: node thumb_props.mjs <videoDir>  -> public/thumb-<id>.json for each variant, and prints the ids.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { applyTheme } from "./theme.mjs";

const here = path.dirname(fileURLToPath(import.meta.url));
const vdir = path.resolve(process.argv[2]);
applyTheme(vdir); // thumbnails use the channel's own design system too
const pub = JSON.parse(fs.readFileSync(path.join(vdir, "publish.json"), "utf8"));
const lock = JSON.parse(fs.readFileSync(path.join(here, "public/assets.lock.json"), "utf8"));
const res = (img) => {
  if (!img?.startsWith("@")) return img;
  const a = lock[img.slice(1)];
  if (!a) throw new Error(`Thumbnail asset not fetched: ${img}`);
  return a.file;
};
const variants = pub.thumbnails || [];
if (!variants.length) throw new Error("publish.json has no thumbnails[] (docs/13 asks for 3 variants)");
for (const v of variants) {
  const t = structuredClone(v);
  for (const k of ["hero", "rival"]) if (t[k]) t[k].img = res(t[k].img);
  if (t.photo) t.photo = res(t.photo);
  fs.writeFileSync(path.join(here, `public/thumb-${v.id}.json`), JSON.stringify(t));
}
console.log(variants.map((v) => v.id).join(" "));
