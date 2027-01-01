import assert from "node:assert/strict";
import { test } from "node:test";
import { runTick, workflowFor } from "./jobs.js";

const at = (hhmm) => Date.parse(`2027-01-10T${hhmm}:00Z`);
const env = { REPO: "o/r", GITHUB_TOKEN: "t" };
const stub = (...statuses) => {
  const calls = [];
  globalThis.fetch = async (url, init) => {
    calls.push([url, init]);
    const status = statuses.shift();
    return new Response(status === 204 ? null : "x", { status });
  };
  return calls;
};

test("each publisher runs twice an hour and YouTube twice a day", () => {
  const count = {};
  for (let m = 0; m < 1440; m++) {
    const w = workflowFor(at("00:00") + m * 60000);
    if (w) count[w] = (count[w] ?? 0) + 1;
  }
  assert.deepEqual(count, { "publish-statics.yml": 48, "publish-reels.yml": 48, "publish-stories.yml": 48, "publish-youtube.yml": 2 });
});

test("the 21:00 Dhaka reel goes out at 15:08 UTC", () => {
  assert.equal(workflowFor(at("15:08")), "publish-reels.yml");
});

test("dispatches main with a user agent", async () => {
  const calls = stub(204);
  await runTick(env, at("15:08"), 0);
  assert.equal(calls[0][0], "https://api.github.com/repos/o/r/actions/workflows/publish-reels.yml/dispatches");
  assert.equal(calls[0][1].body, '{"ref":"main"}');
  assert.ok(calls[0][1].headers["user-agent"]);
});

test("retries a 5xx once, never a 4xx", async () => {
  let calls = stub(502, 204);
  await runTick(env, at("15:01"), 0);
  assert.equal(calls.length, 2);
  calls = stub(401);
  await assert.rejects(runTick(env, at("15:01"), 0), /401/);
  assert.equal(calls.length, 1);
});

test("fails loudly without the token", async () => {
  await assert.rejects(runTick({ REPO: "o/r" }, at("15:01"), 0), /GITHUB_TOKEN/);
});
