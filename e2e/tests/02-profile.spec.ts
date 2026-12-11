import { expect, test } from "@playwright/test";
import { createParty, openAccountMenu, signUp, uniqueEmail } from "./helpers";

test.describe("Profile and avatar menu", () => {
  test("avatar menu shows initials and links", async ({ page }) => {
    await signUp(page, "Meera Iyer", uniqueEmail("Meera"));
    await expect(page.getByRole("button", { name: "Account menu" })).toContainText("MI");
    await openAccountMenu(page);
    for (const item of [/View profile/, /My parties/, /Create a party/, /Sign out/]) {
      await expect(page.getByRole("menuitem", { name: item })).toBeVisible();
    }
    await page.keyboard.press("Escape");
    await expect(page.getByRole("menu")).toHaveCount(0);
  });

  test("view and edit profile name", async ({ page }) => {
    const email = uniqueEmail("Rohan");
    await signUp(page, "Rohan Das", email);
    await openAccountMenu(page);
    await page.getByRole("menuitem", { name: /View profile/ }).click();
    await expect(page.getByRole("heading", { name: "Profile" })).toBeVisible();
    await expect(page.getByText(email).first()).toBeVisible();
    await expect(page.getByText("Email code")).toBeVisible();

    await page.getByRole("button", { name: /Edit profile/ }).click();
    await page.getByLabel("Display name").fill("Rohan D.");
    await page.getByRole("button", { name: "Save changes" }).click();
    await expect(page.getByText("Profile updated.")).toBeVisible();
    await page.reload();
    await expect(page.getByRole("heading", { name: "Rohan D." })).toBeVisible();
  });

  test("cancel edit keeps the old name", async ({ page }) => {
    await signUp(page, "Kavya Rao", uniqueEmail("Kavya"));
    await page.goto("/profile");
    await page.getByRole("button", { name: /Edit profile/ }).click();
    await page.getByLabel("Display name").fill("Something Else");
    await page.getByRole("button", { name: "Cancel" }).click();
    await expect(page.getByRole("heading", { name: "Kavya Rao" })).toBeVisible();
  });

  test("back link returns to the page you came from", async ({ page }) => {
    await signUp(page, "Tara Back", uniqueEmail("Tara"));
    const partyId = await createParty(page, { name: "Back Test" });
    await openAccountMenu(page);
    await page.getByRole("menuitem", { name: /View profile/ }).click();
    await expect(page).toHaveURL(new RegExp(`/profile\\?from=%2Fparty%2F${partyId}`));
    await expect(page.getByText("Parties you host")).toBeVisible();
    await page.getByRole("button", { name: "← Back" }).click();
    await expect(page).toHaveURL(`/party/${partyId}`);
  });
});
