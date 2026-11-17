// Props for the Thumb composition from <videoDir>/publish.json "thumbnail" ("@id" images resolve via assets.lock.json).
// Usage: node thumb_props.mjs <videoDir>  -> public/thumb.json
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const vdir = path.resolve(process.argv[2]);
const t = JSON.parse(fs.readFileSync(path.join(vdir, "publish.json"), "utf8")).thumbnail;
const lock = JSON.parse(fs.readFileSync(path.join(here, "public/assets.lock.json"), "utf8"));
if (t.img?.startsWith("@")) {
  const a = lock[t.img.slice(1)];
  if (!a) throw new Error(`Thumbnail asset not fetched: ${t.img}`);
  t.img = a.file;
}
fs.writeFileSync(path.join(here, "public/thumb.json"), JSON.stringify(t));
console.log("thumb props", t);
