const assert = require("node:assert/strict");
const { chromium } = require("playwright");

const base = process.env.ASSISTANT_BASE_URL || "http://127.0.0.1:5209";
const conversations = [
  { id: "00000000-0000-4000-8000-000000000001", title: "Birinchi suhbat", updated_at: "2026-12-04T08:00:00Z" },
  { id: "00000000-0000-4000-8000-000000000002", title: "Ikkinchi suhbat", updated_at: "2026-12-04T07:00:00Z" },
];
const history = new Map([
  [conversations[0].id, Array.from({ length: 30 }, (_, i) => ({ id: i + 1, role: i % 2 ? "assistant" : "user", text: `Birinchi ${i}: ` + "uzun matn ".repeat(12), links: [] }))],
  [conversations[1].id, [{ id: 1, role: "user", text: "Ikkinchi maxfiy savol", links: [] }]],
]);

(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH || "/usr/bin/chromium", headless: true, args: ["--no-sandbox"] });
  try {
    const page = await browser.newPage({ viewport: { width: 390, height: 844 } });
    const errors = [];
    page.on("pageerror", error => errors.push(error.message));
    await page.route("**/api/v1/**", async route => {
      const request = route.request();
      const url = new URL(request.url());
      const path = url.pathname;
      const method = request.method();
      let body = {};
      let status = 200;
      if (path === "/api/v1/auth/me") {
        body = { id: 1, username: "test", role: "ADMIN", organization: 1, preferences: {} };
      } else if (path === "/api/v1/auth/csrf") {
        body = { csrfToken: "test-token" };
      } else if (path === "/api/v1/assistant/conversations" && method === "GET") {
        body = { results: conversations, next_offset: null };
      } else if (path.startsWith("/api/v1/assistant/conversations/")) {
        const id = path.split("/").at(-1);
        if (method === "DELETE") {
          const index = conversations.findIndex(row => row.id === id);
          conversations.splice(index, 1);
          history.delete(id);
          status = 204;
        } else {
          const row = conversations.find(item => item.id === id);
          body = { ...row, messages: history.get(id) };
        }
      } else if (path === "/api/v1/assistant/message") {
        const input = request.postDataJSON();
        const id = input.conversation_id || "00000000-0000-4000-8000-000000000003";
        if (!input.conversation_id) {
          conversations.unshift({ id, title: input.message, updated_at: "2026-12-04T09:00:00Z" });
          history.set(id, []);
        }
        history.get(id).push({ role: "user", text: input.message }, { role: "assistant", text: "Sinov javobi" });
        body = { answer: "Sinov javobi", source_links: [], suggested_actions: [], route: "faq", conversation_id: id };
      } else if (path.includes("/risks/")) {
        body = { results: [], count: 0, next: null, previous: null };
      }
      await route.fulfill({ status, contentType: "application/json", body: status === 204 ? "" : JSON.stringify(body) });
    });
    await page.goto(base + "/risks");
    const launcher = page.getByRole("button", { name: "UzHi Assistantni ochish" });
    await launcher.waitFor();
    assert.equal(await launcher.evaluate(el => getComputedStyle(el).animationName), "assistant-attention");
    await launcher.click();
    await page.getByRole("button", { name: "Birinchi suhbat" }).click();
    await page.getByText("Birinchi 0:", { exact: false }).waitFor();
    assert.equal(await page.getByText("Ikkinchi maxfiy savol").count(), 0);
    await page.locator(".assistant-messages").evaluate(el => { el.scrollTop = 0; el.dispatchEvent(new Event("scroll")); });
    await page.getByRole("button", { name: "Suhbat oxiriga tushish" }).click();
    await page.waitForFunction(() => {
      const el = document.querySelector(".assistant-messages");
      return el && el.scrollHeight - el.scrollTop - el.clientHeight < 80;
    });
    await page.getByRole("button", { name: "Suhbatlar ro‘yxatiga qaytish" }).click();
    await page.getByRole("button", { name: "Ikkinchi suhbat" }).click();
    await page.getByText("Ikkinchi maxfiy savol").waitFor();
    assert.equal(await page.getByText("Birinchi 0:", { exact: false }).count(), 0);
    await page.getByRole("button", { name: "Shu suhbatni o‘chirish" }).click();
    await page.getByRole("button", { name: "Ha, o‘chirish" }).click();
    await page.getByRole("button", { name: "Yangi suhbat" }).click();
    await page.getByLabel("Savolingiz").fill("Yangi savol");
    await page.getByRole("button", { name: "Yuborish" }).click();
    await page.getByText("Sinov javobi").waitFor();
    await page.keyboard.press("Escape");
    assert.equal(await page.getByRole("dialog").count(), 0);
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), true);
    assert.deepEqual(errors, []);
    console.log("Assistant conversation, delete, jump and mobile interaction passed.");
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
