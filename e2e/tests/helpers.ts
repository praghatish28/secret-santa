import { expect, type Browser, type Page } from "@playwright/test";

export const API = process.env.E2E_API_URL || "http://localhost:8000";
export const MAILPIT = process.env.E2E_MAILPIT_URL || "http://localhost:8025";

let counter = 0;
/** A fresh address per call so tests never collide or hit the code-sending limit. */
export function uniqueEmail(prefix: string) {
  counter += 1;
  const safe = prefix.toLowerCase().replace(/[^a-z0-9]+/g, "") || "user";
  return `${safe}.${Date.now().toString(36)}${counter}@example.com`;
}

type MailSummary = { ID: string; Subject: string; To: { Address: string }[] };

/** All emails Mailpit has captured for an address, newest first. */
export async function mailsTo(page: Page, email: string): Promise<MailSummary[]> {
  const response = await page.request.get(`${MAILPIT}/api/v1/search`, { params: { query: `to:"${email}"` } });
  expect(response.ok()).toBeTruthy();
  return (await response.json()).messages as MailSummary[];
}

/** Waits for an email to `email` whose subject contains `subjectPart`. */
export async function waitForMail(page: Page, email: string, subjectPart: string) {
  let found: MailSummary | undefined;
  await expect.poll(async () => {
    found = (await mailsTo(page, email)).find(m => m.Subject.includes(subjectPart));
    return Boolean(found);
  }, { message: `email "${subjectPart}" to ${email}`, timeout: 15_000 }).toBe(true);
  return found!;
}

/**
 * Runs `send` (which must trigger a login-code email) and returns the code from the NEW email,
 * ignoring any older code emails to the same address.
 */
export async function codeAfter(page: Page, email: string, send: () => Promise<void>) {
  const before = new Set((await mailsTo(page, email)).map(m => m.ID));
  await send();
  let code = "";
  await expect.poll(async () => {
    const fresh = (await mailsTo(page, email)).find(m => !before.has(m.ID) && m.Subject.includes("is your MerryMatch code"));
    code = fresh ? fresh.Subject.match(/\d{6}/)![0] : "";
    return code;
  }, { message: `new login code email to ${email}`, timeout: 15_000 }).not.toBe("");
  return code;
}

/** Signs up through the real UI with an email code. Leaves the page wherever the app redirects. */
export async function signUp(page: Page, name: string, email: string, start = "/login") {
  await page.goto(start);
  await page.getByRole("tab", { name: "Sign up" }).click();
  await page.getByLabel("Full name").fill(name);
  await page.getByLabel("Email").fill(email);
  const code = await codeAfter(page, email, async () => {
    await page.getByRole("button", { name: "Email me a code" }).click();
    await expect(page.getByText(`We sent a 6-digit code to ${email}`)).toBeVisible();
  });
  await page.getByLabel("6-digit code").fill(code);
  await page.getByRole("button", { name: "Create account" }).click();
  await page.waitForURL(url => !url.pathname.startsWith("/login"));
}

/** A brand-new signed-in user in their own browser context (own cookies). */
export async function newUser(browser: Browser, name: string) {
  const context = await browser.newContext();
  const page = await context.newPage();
  const email = uniqueEmail(name);
  await signUp(page, name, email);
  return { context, page, email, name };
}

/** Creates a party through the UI and returns its id (the user lands on the party page). */
export async function createParty(page: Page, opts: { name?: string; budget?: string; wishes?: string } = {}) {
  await page.goto("/party/new");
  await page.getByLabel("Party name").fill(opts.name ?? "Regression Party");
  await page.getByLabel("Party date").fill("2030-12-24");
  await page.getByLabel("Suggested budget").fill(opts.budget ?? "500");
  await page.getByLabel("Maximum wishes per person").fill(opts.wishes ?? "3");
  await page.getByRole("button", { name: "Create Secret Santa party" }).click();
  await page.waitForURL(/\/party\/[0-9a-f-]{36}$/);
  return page.url().split("/").pop()!;
}

/** Admin generates an invite link on the party page and returns it. */
export async function inviteLink(page: Page) {
  await page.getByRole("button", { name: "Generate invite link" }).click();
  const input = page.locator('input[readonly][value*="/join/"]');
  await expect(input).toBeVisible();
  return (await input.inputValue()).replace(/^https?:\/\/[^/]+/, "");
}

/** A signed-in user joins via an invite path like /join/<token>. */
export async function joinParty(page: Page, invitePath: string) {
  await page.goto(invitePath);
  await page.getByRole("button", { name: "Join this party" }).click();
  await page.waitForURL(/\/party\/[0-9a-f-]{36}$/);
}

export async function openAccountMenu(page: Page) {
  await page.getByRole("button", { name: "Account menu" }).click();
  await expect(page.getByRole("menu")).toBeVisible();
}
