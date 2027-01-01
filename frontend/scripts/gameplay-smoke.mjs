import assert from "node:assert/strict";
import { chromium } from "playwright";

const appUrl = process.env.TOGETHERAI_FRONTEND_URL ?? "http://localhost:3000";
const browserPath = process.env.CHROME_PATH ?? "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const stamp = Date.now();
const password = "Together-test-123!";
const errors = [];
const browser = await chromium.launch({ executablePath: browserPath, headless: true, args: ["--no-sandbox"] });

async function register(page, name, email) {
  await page.goto(`${appUrl}/register`);
  await page.getByLabel("Your name").fill(name);
  await page.getByLabel("Email", { exact: true }).fill(email);
  await page.locator('input[autocomplete="new-password"]').nth(0).fill(password);
  await page.locator('input[autocomplete="new-password"]').nth(1).fill(password);
  await page.getByRole("button", { name: "Create account" }).click();
  await page.getByText("A few small steps").waitFor();
}

async function interests(page, values) {
  await page.getByRole("button", { name: "Choose interests" }).click();
  for (const value of values) await page.getByRole("button", { name: new RegExp(value, "i") }).click();
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByText("Bring your person in.").waitFor();
}

async function selectAndSubmitAnswer(page, optionIndex, textAnswer) {
  const submitBtn = page.getByRole("button", { name: /submit answer|submit guess/i });
  await submitBtn.waitFor();
  assert.equal(await submitBtn.isDisabled(), true, "Submit button must be disabled before selecting an answer");

  const radioGroup = page.getByRole("radiogroup", { name: "Choose your answer" });
  if (await radioGroup.count()) {
    const choices = radioGroup.getByRole("radio");
    const count = await choices.count();
    const target = choices.nth(Math.min(optionIndex, count - 1));
    await target.click();
    assert.equal(await target.getAttribute("aria-checked"), "true", "Selected radio option must be marked checked");
  } else {
    await page.getByRole("textbox", { name: "Your answer" }).fill(textAnswer);
  }
  assert.equal(await submitBtn.isEnabled(), true, "Submit button must be enabled after selecting an answer");
  await submitBtn.click();
}

try {
  const contextOne = await browser.newContext();
  const contextTwo = await browser.newContext();
  const contextOutsider = await browser.newContext();
  const first = await contextOne.newPage();
  const second = await contextTwo.newPage();
  const outsider = await contextOutsider.newPage();
  first.on("pageerror", (error) => errors.push(`first player: ${error.message}`));
  second.on("pageerror", (error) => errors.push(`second player: ${error.message}`));

  // 1-2. Register Partner 1 & Partner 2
  await register(first, "Riley", `riley-${stamp}@example.com`);
  await interests(first, ["Music", "Travel"]);
  await first.getByRole("button", { name: "Create our space" }).click();
  const inviteCode = (await first.locator(".font-mono").innerText()).trim();
  assert.ok(inviteCode.length >= 8, "couple invitation code is present");
  await first.getByRole("link", { name: "Go to our space" }).click();
  await first.getByText("A new game, made for you two.").waitFor();

  await register(second, "Sam", `sam-${stamp}@example.com`);
  await interests(second, ["Food", "Movies"]);
  await second.getByLabel("Invitation code").fill(inviteCode);
  await second.getByRole("button", { name: "Join space" }).click();
  await second.getByText("Your space together").waitFor();

  // 3. Generate and open game preview page
  await first.reload();
  await first.getByRole("button", { name: /generate today’s game/i }).click();
  await first.getByRole("heading", { name: /a little more/i }).first().waitFor({ timeout: 20_000 });
  await first.getByRole("link", { name: /play today’s game/i }).click();
  await first.getByText("Game preview").waitFor();
  await first.getByText("How to play").waitFor();
  assert.equal(await first.getByRole("radio").count(), 0, "Preview page must not render interactive radio options");

  // 4. Partner 1 creates the session
  await first.getByRole("button", { name: /play this together/i }).click();
  await first.getByText("Waiting for your partner to join…").waitFor();
  const initialSessionUrl = first.url();
  const sessionId = initialSessionUrl.split("/").at(-1);
  assert.ok(sessionId, "session route includes a session ID");

  // Unauthorized access check with a 3rd user
  await register(outsider, "Outsider", `outsider-${stamp}@example.com`);
  await outsider.goto(`${appUrl}/games/session/${sessionId}`);
  await outsider.locator('p[role="alert"]').waitFor({ timeout: 10_000 });

  // 5. Partner 2 opens same game preview and joins session
  await second.reload();
  await second.getByRole("link", { name: /play today’s game/i }).click();
  await second.getByText("Game preview").waitFor();
  await second.getByRole("button", { name: /play this together/i }).click();
  await first.getByText("Connected with you").waitFor();
  await second.getByText("Connected with you").waitFor();

  // 6-7. Both mark ready -> start game
  await Promise.all([
    first.getByRole("button", { name: /i’m ready to play/i }).click(),
    second.getByRole("button", { name: /i’m ready to play/i }).click(),
  ]);
  await first.getByText("Question 1 of", { exact: false }).first().waitFor();
  await second.getByText("Question 1 of", { exact: false }).first().waitFor();

  const progressLabel = await first.locator("[aria-label^='Question 1 of']").getAttribute("aria-label");
  const totalQuestions = Number(progressLabel?.split(" of ")[1]);
  assert.ok(totalQuestions >= 5, "game has at least five questions");

  // 8-12. Play through all questions
  for (let position = 1; position <= totalQuestions; position += 1) {
    await selectAndSubmitAnswer(first, 0, `Riley answer ${position}`);
    await first.getByText("Waiting for your partner...").waitFor();
    assert.equal(
      await first.getByText(/you both answered|you both chose|this or that reveal|both picks revealed|truth or dare responses/i).count(),
      0,
      "partner answer remains private until both submit"
    );
    assert.equal(
      await first.getByRole("button", { name: /submit answer|submit guess/i }).count(),
      0,
      "duplicate submission prevented after answer is submitted"
    );

    // On question 1, verify page refresh preserves waiting-for-partner state
    if (position === 1) {
      await first.reload();
      await first.getByText("Waiting for your partner...").waitFor({ timeout: 10_000 });
    }

    await selectAndSubmitAnswer(second, 1, `Sam answer ${position}`);
    await first.getByText(/you both answered|you both chose|this or that reveal|both picks revealed|truth or dare responses/i).waitFor();
    await second.getByText(/you both answered|you both chose|this or that reveal|both picks revealed|truth or dare responses/i).waitFor();

    if (position < totalQuestions) {
      await first.getByRole("button", { name: /next question/i }).click();
      await first.locator(`[aria-label="Question ${position + 1} of ${totalQuestions}"]`).waitFor();
      await second.locator(`[aria-label="Question ${position + 1} of ${totalQuestions}"]`).waitFor();
    } else {
      // 13. Finish game
      await first.getByRole("button", { name: /finish game/i }).click();
      await first.waitForURL(`**/games/session/${sessionId}/results`);
      await second.waitForURL(`**/games/session/${sessionId}/results`);
    }
  }

  // 14. Verify results for both partners
  await first.getByRole("heading", { name: /you made it through together/i }).waitFor();
  await second.getByRole("heading", { name: /you made it through together/i }).waitFor();

  // 15. Verify replay creates a new session
  await first.getByRole("link", { name: /play this game again/i }).click();
  await first.getByText("Game preview").waitFor();
  await first.getByRole("button", { name: /play this together/i }).click();
  await first.getByText("Waiting for your partner to join…").waitFor();
  assert.notEqual(first.url().split("/").at(-1), sessionId, "replay creates a fresh session");

  // Also check /analytics renders cleanly for Partner 1
  await first.goto(`${appUrl}/analytics`);
  await first.getByRole("heading", { name: /your analytics/i }).waitFor();
  await first.getByText("Games completed").waitFor();

  assert.deepEqual(errors, [], errors.join("; "));
  console.log("PASS: full two-user Playwright E2E (preview, radio cards, disabled submit, no premature reveal, duplicate prevention, refresh persistence, unauthorized access rejection, simultaneous reveal, completion, results, replay new session, analytics dashboard).");
  await contextOne.close();
  await contextTwo.close();
  await contextOutsider.close();
} finally {
  await browser.close();
}
