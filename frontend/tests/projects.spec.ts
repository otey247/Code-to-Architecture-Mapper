import { expect, test } from "@playwright/test"
import { createUser } from "./utils/privateApi"
import { randomEmail, randomPassword } from "./utils/random"
import { logInUser } from "./utils/user"

test("Projects page is accessible and shows correct title", async ({ page }) => {
  await page.goto("/projects")
  await expect(page.getByRole("heading", { name: "Projects" })).toBeVisible()
  await expect(
    page.getByText("Manage your code repositories and architecture analyses"),
  ).toBeVisible()
})

test("New Project button is visible", async ({ page }) => {
  await page.goto("/projects")
  await expect(
    page.getByRole("button", { name: "New Project" }),
  ).toBeVisible()
})

test.describe("Projects management", () => {
  test.use({ storageState: { cookies: [], origins: [] } })
  let email: string
  const password = randomPassword()

  test.beforeAll(async () => {
    email = randomEmail()
    await createUser({ email, password })
  })

  test.beforeEach(async ({ page }) => {
    await logInUser(page, email, password)
    await page.goto("/projects")
  })

  test("Create project dialog opens", async ({ page }) => {
    await page.getByRole("button", { name: "New Project" }).click()
    await expect(page.getByRole("dialog")).toBeVisible()
    await expect(
      page.getByRole("heading", { name: "New Project" }),
    ).toBeVisible()
  })

  test("Create project dialog can be cancelled", async ({ page }) => {
    await page.getByRole("button", { name: "New Project" }).click()
    await expect(page.getByRole("dialog")).toBeVisible()
    await page.getByRole("button", { name: "Cancel" }).click()
    await expect(page.getByRole("dialog")).not.toBeVisible()
  })

  test("Title is required to create a project", async ({ page }) => {
    await page.getByRole("button", { name: "New Project" }).click()
    await page.getByLabel("Title").fill("")
    await page.getByLabel("Title").blur()
    await expect(page.getByText("Title is required")).toBeVisible()
  })
})

test.describe("Projects empty state", () => {
  test.use({ storageState: { cookies: [], origins: [] } })

  test("Shows empty state when no projects exist", async ({ page }) => {
    const email = randomEmail()
    const password = randomPassword()
    await createUser({ email, password })
    await logInUser(page, email, password)

    await page.goto("/projects")

    await expect(page.getByText("No projects yet")).toBeVisible()
    await expect(
      page.getByText("Create a new project to get started"),
    ).toBeVisible()
  })
})
