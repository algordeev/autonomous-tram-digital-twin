// Runs the İzmir Konak calibration grid: empty mass × auxiliary power, the
// no-storage strategy (İzmir trams have no storage), over the full service
// day. Each case is one run-energy-case.mjs process; cases run in parallel and
// finished cases are skipped, so the script can be resumed.
//
//   node scripts/izmir-calibration-grid.mjs --mass 35000,40000,45000,50000 \
//     --aux 0,30,60 [--jobs 8] [--out outputs/calibration/grid]
//     [--start-minute 350 --warmup-minutes 10 --window-minutes 1100]
//
// Writes one JSON report per case and grid.csv with every case's row.
import { spawn } from "node:child_process";
import { existsSync } from "node:fs";
import { mkdir, readFile } from "node:fs/promises";
import { cpus } from "node:os";
import { resolve } from "node:path";
import { parseArgs } from "node:util";
import { appendCsv } from "./lib/energy-case.mjs";

const { values } = parseArgs({
  options: {
    mass: { type: "string", default: "35000,40000,45000,50000" },
    aux: { type: "string", default: "0,30,60" },
    jobs: { type: "string", default: String(Math.max(1, cpus().length)) },
    out: { type: "string", default: "outputs/calibration/grid" },
    // Service day: line opens 06:00 and closes 00:20; the first 10 min
    // (05:50-06:00, trams leaving their start positions) are excluded.
    "start-minute": { type: "string", default: "350" },
    "warmup-minutes": { type: "string", default: "10" },
    "window-minutes": { type: "string", default: "1100" },
    "timestep-ms": { type: "string", default: "50" },
  },
});

const list = (text) => text.split(",").map(Number).filter((value) => Number.isFinite(value));
const out = resolve(values.out);
await mkdir(out, { recursive: true });
const cases = list(values.mass).flatMap((mass) => list(values.aux).map((aux) => ({ mass, aux })));
const name = ({ mass, aux }) => `m${mass}_a${aux}_dt${values["timestep-ms"]}`;
const pending = cases.filter((item) => !existsSync(resolve(out, `${name(item)}.json`)));
console.log(`${cases.length} cases, ${pending.length} to run, ${values.jobs} in parallel`);

const runOne = (item) => new Promise((done, fail) => {
  const json = resolve(out, `${name(item)}.json`);
  const child = spawn(process.execPath, [
    "scripts/run-energy-case.mjs", "--scenario", "izmir-konak", "--strategy", "none",
    "--start-minute", values["start-minute"], "--warmup-minutes", values["warmup-minutes"],
    "--window-minutes", values["window-minutes"], "--timestep-ms", values["timestep-ms"],
    "--empty-mass-kg", String(item.mass), "--aux-power-kw", String(item.aux),
    "--json", json, "--emit-json",
  ], { stdio: ["ignore", "pipe", "pipe"] });
  let stdout = "";
  let stderr = "";
  child.stdout.on("data", (chunk) => { stdout += chunk; });
  child.stderr.on("data", (chunk) => { stderr += chunk; });
  child.on("close", async (code) => {
    if (code !== 0) return fail(new Error(`${name(item)} failed (exit ${code}):\n${stderr}`));
    const { rows } = JSON.parse(stdout.trim().split("\n").pop());
    await appendCsv(resolve(out, "grid.csv"), rows);
    console.log(`${name(item)}: ${rows[0].grid_wh_per_vkm} Wh/vkm (${rows[0].runtime_s} s)`);
    done();
  });
});

const queue = [...pending];
await Promise.all(Array.from({ length: Math.min(Number(values.jobs), queue.length) }, async () => {
  while (queue.length) await runOne(queue.shift());
}));
const rows = existsSync(resolve(out, "grid.csv")) ? (await readFile(resolve(out, "grid.csv"), "utf8")).trim().split("\n").length - 1 : 0;
console.log(`Done: ${rows} rows in ${resolve(out, "grid.csv")}`);
