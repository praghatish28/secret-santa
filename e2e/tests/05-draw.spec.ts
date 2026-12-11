import { expect, test, type Page } from "@playwright/test";
import { createParty, inviteLink, joinParty, newUser, signUp, uniqueEmail, waitForMail } from "./helpers";

type Person = { page: Page; name: string; email: string };

async function setUpGroup(page: Page, browser: import("@playwright/test").Browser, size: number) {
  const adminEmail = uniqueEmail("Admin");
  await signUp(page, "Admin Person", adminEmail);
  const partyId = await createParty(page, { name: "Draw Party" });
  const path = await inviteLink(page);
  const people: Person[] = [{ page, name: "Admin Person", email: adminEmail }];
  for (const name of ["Bea Member", "Cy Member", "Dee Member"].slice(0, size - 1)) {
    const friend = await newUser(browser, name);
    await joinParty(friend.page, path);
    people.push(friend);
  }
  await page.reload();
  await expect(page.getByText(`${size} participants`)).toBeVisible();
  return { people, partyId };
}

async function reveal(person: Person) {
  await person.page.reload();
  await person.page.getByRole("button", { name: "Reveal my person" }).click();
  const match = person.page.locator(".success", { hasText: "You're gifting" });
  await expect(match).toBeVisible();
  return (await match.locator("strong").first().innerText()).trim();
}

test.describe("Draw, reveal, reshuffle, reopen", () => {
  test.beforeEach(async ({ page }) => { page.on("dialog", dialog => dialog.accept()); });

  test("members wait until the admin draws", async ({ page, browser }) => {
    const { people } = await setUpGroup(page, browser, 2);
    await people[1].page.reload();
    await expect(people[1].page.getByText("Waiting for admin to draw")).toBeVisible();
    await expect(people[1].page.getByRole("button", { name: "Draw Secret Santa" })).toHaveCount(0);
  });

  test("draw, everyone is emailed and reveals someone else in one loop", async ({ page, browser }) => {
    const { people } = await setUpGroup(page, browser, 3);
    // A wish from each member, so we can check the recipient's wishlist is shown.
    for (const person of people) {
      await person.page.reload();
      await person.page.getByRole("button", { name: "Add a wish" }).click();
      await person.page.getByLabel("Gift idea").fill(`${person.name} wants socks`);
      await person.page.getByRole("button", { name: "Add to wishlist" }).click();
      await expect(person.page.getByText("1/3 added.")).toBeVisible();
    }
    await page.getByRole("button", { name: "Draw Secret Santa" }).click();
    await expect(page.getByText("The draw is complete! Everyone has been emailed.")).toBeVisible();
    await expect(page.getByText("Your wishlist is locked after the draw.")).toBeVisible();

    const mapping: Record<string, string> = {};
    for (const person of people) {
      await waitForMail(person.page, person.email, "draw for Draw Party is done");
      mapping[person.name] = await reveal(person);
      expect(mapping[person.name]).not.toBe(person.name);
      await expect(person.page.locator(".success")).toContainText(`${mapping[person.name]} wants socks`);
    }
    expect(new Set(Object.values(mapping)).size).toBe(3); // everyone receives exactly once

    await page.reload();
    await expect(page.getByText("Admin tools · 3 of 3 have revealed their match")).toBeVisible();
  });

  test("admin reshuffles: everyone gets someone new and is emailed", async ({ page, browser }) => {
    const { people } = await setUpGroup(page, browser, 4);
    await page.getByRole("button", { name: "Draw Secret Santa" }).click();
    const before: Record<string, string> = {};
    for (const person of people) before[person.name] = await reveal(person);

    await page.reload();
    await page.getByRole("button", { name: /Reshuffle/ }).click();
    await expect(page.getByText("The draw was reshuffled. Everyone has been emailed.")).toBeVisible();
    await expect(page.getByText("Draw reshuffled 1 time by the admin.")).toBeVisible();

    for (const person of people) {
      await waitForMail(person.page, person.email, "was reshuffled");
      const after = await reveal(person);
      expect(after).not.toBe(person.name);
      expect(after).not.toBe(before[person.name]);
      await expect(person.page.getByText("Draw reshuffled 1 time by the admin.")).toBeVisible();
    }
    await expect(people[1].page.getByRole("button", { name: /Reshuffle/ })).toHaveCount(0); // members can't
  });

  test("reshuffle is hidden with only two people", async ({ page, browser }) => {
    await setUpGroup(page, browser, 2);
    await page.getByRole("button", { name: "Draw Secret Santa" }).click();
    await expect(page.getByText("Reshuffle needs 3+ people")).toBeVisible();
    await expect(page.getByRole("button", { name: /Reshuffle/ })).toHaveCount(0);
    await expect(page.getByRole("button", { name: /Reopen party/ })).toBeVisible();
  });

  test("admin reopens the party: draw cancelled, members emailed, wishlists unlock", async ({ page, browser }) => {
    const { people } = await setUpGroup(page, browser, 3);
    await page.getByRole("button", { name: "Draw Secret Santa" }).click();
    await expect(page.getByRole("button", { name: /Reopen party/ })).toBeVisible();
    await page.getByRole("button", { name: /Reopen party/ }).click();
    await expect(page.getByText("The draw was cancelled and the party is open again.")).toBeVisible();
    await expect(page.getByRole("button", { name: "Draw Secret Santa" })).toBeVisible();

    const member = people[1];
    await waitForMail(member.page, member.email, "was cancelled");
    await member.page.reload();
    await expect(member.page.getByText("Waiting for admin to draw")).toBeVisible();
    await expect(member.page.getByRole("button", { name: "Add a wish" })).toBeVisible();
  });
});
