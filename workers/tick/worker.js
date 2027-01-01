import { runTick } from "./jobs.js";

export default {
  async scheduled(event, env) {
    await runTick(env, event.scheduledTime);
  },
};
