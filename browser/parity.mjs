import {readFileSync} from "node:fs";
import {strict as assert} from "node:assert";
import {rank} from "./client.mjs";

const index = JSON.parse(readFileSync("dist/index.json"));
const cases = JSON.parse(readFileSync(0, "utf8"));
for (const [question, expected] of cases) {
  assert.deepEqual(rank(index, question), expected, question);
}
console.log("Browser and SQLite agree on all " + cases.length + " top-five rankings.");
