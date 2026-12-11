import { expect, test, type Page } from "@playwright/test";
import { createParty, signUp, uniqueEmail } from "./helpers";

async function openAddWish(page: Page) {
  await page.getByRole("button", { name: "Add a wish" }).click();
  const dialog = page.getByRole("dialog", { name: "Add a wish" });
  await expect(dialog).toBeVisible();
  return dialog;
}

test.describe("Wishlist", () => {
  test.beforeEach(async ({ page }) => {
    await signUp(page, "Wish Maker", uniqueEmail("Wish"));
    await createParty(page, { name: "Wish Party", budget: "500", wishes: "2" });
  });

  test("empty state and budget placeholder", async ({ page }) => {
    await expect(page.getByText("No wishes yet. Tap + to add your first gift idea.")).toBeVisible();
    const dialog = await openAddWish(page);
    await expect(dialog.getByLabel("Estimated price (optional)")).toHaveAttribute("placeholder", "Budget: up to INR 500");
    await expect(dialog.getByLabel("Gift idea")).toBeFocused();
  });

  test("over-budget hint appears and disappears", async ({ page }) => {
    const dialog = await openAddWish(page);
    const price = dialog.getByLabel("Estimated price (optional)");
    await price.fill("800");
    await expect(dialog.getByText("Above the suggested budget of INR 500.")).toBeVisible();
    await price.fill("300");
    await expect(dialog.getByText("Above the suggested budget")).toHaveCount(0);
  });

  test("add a wish through the popup and expand its details", async ({ page }) => {
    const dialog = await openAddWish(page);
    await dialog.getByLabel("Gift idea").fill("Noise-cancelling headphones");
    await dialog.getByLabel("Description (optional)").fill("Over-ear, black");
    await dialog.getByLabel("Estimated price (optional)").fill("450");
    await dialog.getByLabel("Priority").selectOption({ label: "High" });
    await dialog.getByLabel("Product link (optional)").fill("https://www.example.com/headphones");
    await dialog.getByRole("button", { name: "Add to wishlist" }).click();

    await expect(dialog).toHaveCount(0);
    await expect(page.getByText("1/2 added.")).toBeVisible();
    const card = page.locator(".wish-card", { hasText: "Noise-cancelling headphones" });
    await expect(card).toContainText("High");
    await expect(card).toContainText("INR 450");
    await expect(card).not.toContainText("Over-ear, black"); // collapsed

    await card.getByRole("button", { name: /View details/ }).click();
    await expect(card).toContainText("Over-ear, black");
    await expect(card.getByRole("link", { name: /example\.com/ })).toHaveAttribute("href", "https://www.example.com/headphones");
    await card.getByRole("button", { name: /Hide details/ }).click();
    await expect(card).not.toContainText("Over-ear, black");
  });

  test("popup closes with Esc, Cancel and backdrop without saving", async ({ page }) => {
    let dialog = await openAddWish(page);
    await dialog.getByLabel("Gift idea").fill("Not saved");
    await page.keyboard.press("Escape");
    await expect(dialog).toHaveCount(0);

    dialog = await openAddWish(page);
    await dialog.getByRole("button", { name: "Cancel" }).click();
    await expect(dialog).toHaveCount(0);

    dialog = await openAddWish(page);
    await page.locator(".modal-backdrop").click({ position: { x: 5, y: 5 } });
    await expect(dialog).toHaveCount(0);
    await expect(page.getByText("0/2 added.")).toBeVisible();
  });

  test("wish limit hides the + button; removing a wish brings it back", async ({ page }) => {
    for (const title of ["First wish", "Second wish"]) {
      const dialog = await openAddWish(page);
      await dialog.getByLabel("Gift idea").fill(title);
      await dialog.getByRole("button", { name: "Add to wishlist" }).click();
      await expect(dialog).toHaveCount(0);
    }
    await expect(page.getByText("2/2 added.")).toBeVisible();
    await expect(page.getByRole("button", { name: "Add a wish" })).toHaveCount(0);
    await expect(page.getByText("You've reached the limit of 2 wishes.")).toBeVisible();

    const card = page.locator(".wish-card", { hasText: "First wish" });
    await card.getByRole("button", { name: /View details/ }).click();
    await card.getByRole("button", { name: "Remove" }).click();
    await expect(page.getByText("1/2 added.")).toBeVisible();
    await expect(page.getByRole("button", { name: "Add a wish" })).toBeVisible();
  });

  test("server validation error stays inside the popup", async ({ page }) => {
    const dialog = await openAddWish(page);
    await dialog.getByLabel("Gift idea").fill("Bad link");
    // Bypass the browser's own URL check to exercise the API's validation message.
    await dialog.getByLabel("Product link (optional)").evaluate(el => el.setAttribute("type", "text"));
    await dialog.getByLabel("Product link (optional)").fill("ftp://example.com/x");
    await dialog.getByRole("button", { name: "Add to wishlist" }).click();
    await expect(dialog.getByText("Product URL must use http or https")).toBeVisible();
    await expect(dialog.getByLabel("Gift idea")).toHaveValue("Bad link");
  });
});
