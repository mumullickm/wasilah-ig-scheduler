# wasilah-tick

Cloudflare Worker that starts the Wasilah publishers on time. GitHub starts this repo's scheduled runs hours late, but a `workflow_dispatch` run starts at once, so the Worker sends those.

| UTC minute | Workflow |
|---|---|
| :01, :31 | `publish-statics.yml` |
| :08, :38 | `publish-reels.yml` |
| :15, :45 | `publish-stories.yml` |
| 15:22, 17:22 only | `publish-youtube.yml` (the second is a retry) |

The publishers share the `wasilah-publisher` concurrency group, where a new run cancels one that is waiting. The 7 minute gaps prevent that. A run with nothing due posts nothing.

Carousels are left out: `carousels.json` has nothing due after 10 Dec 2026. Add a slot in `jobs.js` if new ones are queued.

Cost: 168 invocations a day, inside the Workers free plan (100,000 a day, 5 cron triggers per account). Actions minutes are free on a public repo.

## Set up

    npx wrangler@4 deploy
    npx wrangler@4 secret put GITHUB_TOKEN

`GITHUB_TOKEN` is a fine-grained token for this repo only, with Actions read and write. When it expires every tick fails with 401.

## Check

    node --test jobs.test.mjs
    npx wrangler@4 tail
    gh run list -R mumullickm/wasilah-ig-scheduler -e workflow_dispatch

## Switch off

Set `crons = []` in `wrangler.toml` and run `npx wrangler@4 deploy`, or remove the cron trigger in the Cloudflare dashboard (Workers, wasilah-tick, Settings, Triggers). Put the `schedule:` blocks back in the workflows if GitHub should take over.
