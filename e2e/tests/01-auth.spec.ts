import { expect, test } from "@playwright/test";
import { API, codeAfter, openAccountMenu, signUp, uniqueEmail } from "./helpers";

test.describe("Auth: sign up, log in, log out", () => {
  test("signed-out home page offers sign up and log in", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByRole("heading", { name: /Make gifting/ })).toBeVisible();
    await expect(page.getByRole("link", { name: "Sign up" })).toHaveAttribute("href", "/login");
    await expect(page.getByRole("link", { name: "Log in" })).toHaveAttribute("href", "/login?mode=login");
  });

  test("login page offers Google and email options", async ({ page }) => {
    await page.goto("/login");
    await expect(page.getByRole("link", { name: "Continue with Google" }))
      .toHaveAttribute("href", `${API}/api/v1/auth/google?next=%2F`);
    await expect(page.getByRole("tab", { name: "Sign up" })).toHaveAttribute("aria-selected", "true");
    await expect(page.getByLabel("Full name")).toBeVisible();
    await page.getByRole("tab", { name: "Log in" }).click();
    await expect(page.getByLabel("Full name")).toHaveCount(0);
  });

  test("sign up with email code, log out, log back in", async ({ page }) => {
    const email = uniqueEmail("Anika");
    await signUp(page, "Anika Test", email);
    await expect(page).toHaveURL("/");
    await expect(page.getByRole("heading", { name: "Hello, Anika!" })).toBeVisible();

    await openAccountMenu(page);
    await expect(page.getByRole("menu")).toContainText(email);
    await page.getByRole("menuitem", { name: /Sign out/ }).click();
    await expect(page.getByRole("link", { name: "Sign up" })).toBeVisible();

    await page.goto("/login?mode=login");
    await page.getByLabel("Email").fill(email.toUpperCase());
    const code = await codeAfter(page, email, () => page.getByRole("button", { name: "Email me a code" }).click());
    await page.getByLabel("6-digit code").fill(code);
    await page.getByRole("button", { name: "Log in" }).last().click();
    await expect(page.getByRole("heading", { name: "Hello, Anika!" })).toBeVisible();
  });

  test("wrong code shows remaining tries", async ({ page }) => {
    const email = uniqueEmail("Wrong");
    await page.goto("/login");
    await page.getByLabel("Full name").fill("Wrong Code");
    await page.getByLabel("Email").fill(email);
    const code = await codeAfter(page, email, () => page.getByRole("button", { name: "Email me a code" }).click());
    await page.getByLabel("6-digit code").fill(code === "000000" ? "111111" : "000000");
    await page.getByRole("button", { name: "Create account" }).click();
    await expect(page.getByText("Incorrect code. 4 tries left.")).toBeVisible();
    await expect(page).toHaveURL(/\/login/);
  });

  test("log in with an unknown email explains what to do", async ({ page }) => {
    await page.goto("/login?mode=login");
    await page.getByLabel("Email").fill(uniqueEmail("Ghost"));
    await page.getByRole("button", { name: "Email me a code" }).click();
    await expect(page.getByText("No account found for this email. Sign up first.")).toBeVisible();
  });

  test("signing up twice with the same email is refused", async ({ page, browser }) => {
    const email = uniqueEmail("Dup");
    await signUp(page, "Dup One", email);
    const other = await (await browser.newContext()).newPage();
    await other.goto("/login");
    await other.getByLabel("Full name").fill("Dup Two");
    await other.getByLabel("Email").fill(email);
    await other.getByRole("button", { name: "Email me a code" }).click();
    await expect(other.getByText(/already exists\. Log in instead/)).toBeVisible();
  });

  test("protected pages send signed-out visitors to sign in", async ({ page }) => {
    await page.goto("/profile");
    await expect(page.getByRole("heading", { name: "Sign in to see your profile" })).toBeVisible();
    await page.getByRole("link", { name: "Sign in" }).last().click();
    await expect(page).toHaveURL("/login?next=%2Fprofile");
  });
});
