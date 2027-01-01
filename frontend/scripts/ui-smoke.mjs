import assert from "node:assert/strict";
import { chromium } from "playwright";

const browser = await chromium.launch({
  executablePath: "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
  headless: true,
  args: ["--no-sandbox"],
});
const errors = [];
const stamp = `${Date.now()}`;

async function register(page, name, email) {
  await page.goto("http://localhost:3001/register");
  await page.getByLabel("Your name").fill(name);
  await page.getByLabel("Email", { exact: true }).fill(email);
  await page.locator('input[autocomplete="new-password"]').nth(0).fill("Together-test-123!");
  await page.locator('input[autocomplete="new-password"]').nth(1).fill("Together-test-123!");
  await page.getByRole("button", { name: "Create account" }).click();
  await page.getByText("A few small steps").waitFor();
}

async function selectInterests(page, values) {
  await page.getByRole("button", { name: "Choose interests" }).click();
  for (const value of values) await page.getByRole("button", { name: new RegExp(value, "i") }).click();
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByText("Bring your person in.").waitFor();
}

try {
  const context1 = await browser.newContext();
  const page1 = await context1.newPage();
  const email1 = `riley-${stamp}@example.com`;
  page1.on("pageerror", error => errors.push(`page1: ${error.message}`));
  await page1.goto("http://localhost:3001/");
  assert.match(await page1.locator("h1").innerText(), /Make Every Day/);
  await page1.getByRole("link", { name: /Get started/i }).click();
  await register(page1, "Riley", email1);
  await selectInterests(page1, ["Music", "Travel"]);
  await page1.getByRole("button", { name: "Create our space" }).click();
  const code = (await page1.locator(".font-mono").innerText()).trim();
  assert.ok(code.length >= 8, "invite code is visible");
  await page1.getByRole("link", { name: "Go to our space" }).click();
  await page1.getByText("A new game, made for you two.").waitFor();

  const context2 = await browser.newContext();
  const page2 = await context2.newPage();
  page2.on("pageerror", error => errors.push(`page2: ${error.message}`));
  await page2.goto("http://localhost:3001/register");
  await register(page2, "Sam", `sam-${stamp}@example.com`);
  await selectInterests(page2, ["Food"]);
  await page2.getByLabel("Invitation code").fill(code);
  await page2.getByRole("button", { name: "Join space" }).click();
  await page2.getByText("Your space together").waitFor();

  await page1.reload();
  await page1.getByRole("button", { name: /Generate today’s game/ }).click();
  await page1.getByRole("heading", { name: /A little more/ }).first().waitFor({ timeout: 15000 });
  await page1.getByRole("link", { name: /Play today’s game/ }).click();
  await page1.getByText("How to play").waitFor();
  const questionTitles = await page1.locator("main h2").allTextContents();
  assert.equal(questionTitles.length, 5, "all five game questions are rendered");
  assert.equal(new Set(questionTitles).size, 5, "all rendered game questions are distinct");
  await page1.getByRole("link", { name: /Back to your space/ }).click();
  await page1.getByRole("link", { name: "Our games" }).click();
  await page1.getByRole("heading", { name: "Your game shelf." }).waitFor();
  await page1.getByRole("link", { name: "Profile" }).click();
  await page1.getByRole("heading", { name: "Your profile." }).waitFor();
  await page1.getByLabel("Your name").fill("Riley Updated");
  await page1.getByRole("button", { name: "Save profile" }).click();
  await page1.getByRole("status").getByText("Your name is all saved.").waitFor();
  await page1.getByRole("button", { name: "Log out" }).click();
  await page1.waitForURL("http://localhost:3001/");
  await page1.goto("http://localhost:3001/login");
  await page1.getByLabel("Email").fill(email1);
  await page1.getByLabel("Password").fill("Together-test-123!");
  await page1.getByRole("button", { name: "Log in" }).click();
  await page1.waitForURL("**/dashboard");
  await page1.setViewportSize({ width: 390, height: 844 });
  assert.ok(await page1.getByRole("link", { name: "Our games" }).isVisible(), "mobile navigation is visible");
  const hasHorizontalOverflow = await page1.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
  assert.equal(hasHorizontalOverflow, false, "mobile dashboard has no horizontal overflow");
  assert.deepEqual(errors, [], `browser page errors: ${errors.join("; ")}`);
  console.log("PASS: landing, two registrations, interests, couple create/invite/join, game generation/detail, history, profile save, logout/login, navigation; no page errors.");
  await context1.close();
  await context2.close();
} finally {
  await browser.close();
}
