const generateRandomSuffix = () =>
  crypto.randomUUID().replace(/-/g, "").substring(0, 12)

export const randomEmail = () => `test_${generateRandomSuffix()}@example.com`

export const randomTeamName = () => `Team ${generateRandomSuffix()}`

export const randomPassword = () => `Pw!${generateRandomSuffix()}`

export const slugify = (text: string) =>
  text
    .toLowerCase()
    .replace(/\s+/g, "-")
    .replace(/[^\w-]+/g, "")

export const randomItemTitle = () => `Item ${generateRandomSuffix()}`

export const randomItemDescription = () =>
  `Description ${generateRandomSuffix()}`
