// All publishers share the `wasilah-publisher` concurrency group, and GitHub
// cancels a waiting run when a newer one arrives. One workflow per minute slot,
// 7 minutes apart, keeps them from cancelling each other.
const SLOTS = {
  1: "publish-statics.yml",
  31: "publish-statics.yml",
  8: "publish-reels.yml",
  38: "publish-reels.yml",
  15: "publish-stories.yml",
  45: "publish-stories.yml",
};
const YOUTUBE_MINUTE = 22;
const YOUTUBE_HOURS_UTC = [15, 17];

export function workflowFor(scheduledTime) {
  const at = new Date(scheduledTime);
  const minute = at.getUTCMinutes();
  if (minute === YOUTUBE_MINUTE) {
    return YOUTUBE_HOURS_UTC.includes(at.getUTCHours()) ? "publish-youtube.yml" : null;
  }
  return SLOTS[minute] ?? null;
}

async function dispatch(env, workflow) {
  const response = await fetch(`https://api.github.com/repos/${env.REPO}/actions/workflows/${workflow}/dispatches`, {
    method: "POST",
    headers: {
      authorization: `Bearer ${env.GITHUB_TOKEN}`,
      accept: "application/vnd.github+json",
      "content-type": "application/json",
      "user-agent": "wasilah-tick",
      "x-github-api-version": "2022-11-28",
    },
    body: JSON.stringify({ ref: "main" }),
  });
  const body = await response.text();
  if (!response.ok) {
    const error = new Error(`${workflow} answered ${response.status}: ${body.slice(0, 300)}`);
    error.retry = response.status >= 500;
    throw error;
  }
  console.log(`${workflow}: dispatched (${response.status})`);
}

export async function runTick(env, scheduledTime, waitMs = 15000) {
  const workflow = workflowFor(scheduledTime);
  if (!workflow) return;
  if (!env.GITHUB_TOKEN) throw new Error("GITHUB_TOKEN secret is not set");
  try {
    await dispatch(env, workflow);
  } catch (error) {
    if (error.retry === false) throw error;
    await new Promise((resolve) => setTimeout(resolve, waitMs));
    await dispatch(env, workflow);
  }
}
