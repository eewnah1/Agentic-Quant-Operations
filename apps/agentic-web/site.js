import { ChatFollow } from "./chat-follow.js";

export class AssistantMount {
  static GREETING = "I can run grounded quantitative analysis, explain portfolio risk, update the visible watchlist when you ask, and save named scenarios in this browser. This is research software, not financial advice.";

  static async start() {
    const status = document.querySelector("#assistant-status");
    const siteBase = new URL("./", import.meta.url).href;
    try {
      const { boot } = await import("./runtime/index.js");
      const booted = await boot("#agent-app", {
        originUrl: siteBase,
        sandboxWorkerUrl: new URL("runtime/sandbox-worker.js", siteBase).href,
      });
      AssistantMount.engine = booted.engine;
      ChatFollow.start(document.querySelector("#agent-app"));
      status.textContent = "Open agent network connected to this page.";
      AssistantMount.greet();
      return booted.engine;
    } catch (error) {
      status.textContent = "The agent network could not load. Manual analysis remains available.";
      console.error("Assistant startup failed", error);
      return null;
    }
  }

  static greet() {
    const first = document.querySelector("#ns-msgs .ns-msg.bot");
    if (first) first.textContent = AssistantMount.GREETING;
  }
}

if (document.querySelector("#agent-app")) AssistantMount.start();
