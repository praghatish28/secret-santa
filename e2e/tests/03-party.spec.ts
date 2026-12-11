import { expect, test } from "@playwright/test";
import { createParty, inviteLink, joinParty, newUser, signUp, uniqueEmail, waitForMail } from "./helpers";

test.describe("Parties and invitations", () => {
  test("create a party and see it on the dashboard", async ({ page }) => {
    await signUp(page, "Host One", uniqueEmail("Host"));
    await createParty(page, { name: "Diwali Gifts", budget: "750" });
    await expect(page.getByRole("heading", { name: "Diwali Gifts" })).toBeVisible();
    await expect(page.getByText("Suggested budget INR 750")).toBeVisible();
    await expect(page.getByText("Admin", { exact: true })).toBeVisible();
    await page.goto("/");
    await expect(page.getByRole("link", { name: /Diwali Gifts/ })).toContainText("1 participants");
  });

  test("generate invite link with copy and share options", async ({ page, context }) => {
    // Force the fallback share options (headless browsers usually lack the system share sheet).
    await context.addInitScript(() => { Object.defineProperty(navigator, "share", { value: undefined }); });
    await signUp(page, "Share Host", uniqueEmail("Share"));
    await createParty(page);
    const path = await inviteLink(page);
    expect(path).toMatch(/^\/join\/[\w-]{20,}$/);
    await expect(page.getByRole("button", { name: "Copy link" })).toBeVisible();
    await page.getByRole("button", { name: "Share link" }).click();
    await expect(page.getByRole("link", { name: "WhatsApp" })).toHaveAttribute("href", /wa\.me.*join/);
    await expect(page.getByRole("link", { name: "Telegram" })).toBeVisible();
    await expect(page.getByRole("link", { name: "Email" })).toHaveAttribute("href", /^mailto:/);
  });

  test("friend signs up from the invite and joins; admin is emailed", async ({ page, browser }) => {
    const hostEmail = uniqueEmail("Inviter");
    await signUp(page, "Inviter Host", hostEmail);
    await createParty(page, { name: "Join Test" });
    const path = await inviteLink(page);

    const friendPage = await (await browser.newContext()).newPage();
    await friendPage.goto(path);
    await expect(friendPage.getByRole("heading", { name: "Join Test" })).toBeVisible();
    await friendPage.getByRole("link", { name: "Sign in or sign up to join" }).click();
    await expect(friendPage).toHaveURL(new RegExp(`/login\\?next=${encodeURIComponent(path).replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}`));
    await signUp(friendPage, "Friend Joiner", uniqueEmail("Friend"), friendPage.url());
    await expect(friendPage).toHaveURL(path);
    await friendPage.getByRole("button", { name: "Join this party" }).click();
    await friendPage.waitForURL(/\/party\//);
    await expect(friendPage.getByText("2 participants")).toBeVisible();
    await expect(friendPage.getByRole("button", { name: "Generate invite link" })).toHaveCount(0); // not admin

    await waitForMail(page, hostEmail, "Friend Joiner joined Join Test");
    await page.reload();
    await expect(page.getByText("Friend Joiner")).toBeVisible();
  });

  test("participants list shows each person's avatar", async ({ page, browser }) => {
    await signUp(page, "Avatar Host", uniqueEmail("AvHost"));
    await createParty(page);
    const path = await inviteLink(page);
    const friend = await newUser(browser, "Bina Shah");
    await joinParty(friend.page, path);
    await page.reload();
    const participants = page.locator(".panel", { has: page.getByRole("heading", { name: "Participants" }) });
    await expect(participants.locator(".avatar")).toHaveCount(2);
    await expect(participants).toContainText("BS");
  });

  test("invalid invite link shows an error", async ({ page }) => {
    await page.goto("/join/this-token-does-not-exist");
    await expect(page.getByText("Invitation invalid or expired").first()).toBeVisible();
  });
});
