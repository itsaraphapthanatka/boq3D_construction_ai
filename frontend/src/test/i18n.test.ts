import { describe, expect, it } from "vitest"

// Auto-discovers every per-page message module so new pages are covered without editing this test.
const modules = import.meta.glob<{
  messages: { en: Record<string, string>; th: Record<string, string> }
}>("../lib/messages/*.ts", { eager: true })

const placeholders = (s: string): string[] =>
  Array.from(s.matchAll(/\{(\w+)\}/g), (m) => m[1]).sort()

describe("i18n message parity", () => {
  it("discovers the message modules", () => {
    expect(Object.keys(modules).length).toBeGreaterThan(0)
  })

  for (const [path, mod] of Object.entries(modules)) {
    const name = path.split("/").pop()
    const { en, th } = mod.messages

    it(`${name}: EN and TH expose identical keys`, () => {
      expect(Object.keys(th).sort()).toEqual(Object.keys(en).sort())
    })

    it(`${name}: placeholders match per key and no value is empty`, () => {
      for (const [key, enVal] of Object.entries(en)) {
        const thVal = th[key]
        expect(enVal.trim().length, `${name}:${key} EN empty`).toBeGreaterThan(0)
        expect((thVal ?? "").trim().length, `${name}:${key} TH empty`).toBeGreaterThan(0)
        expect(placeholders(thVal ?? ""), `${name}:${key} placeholder mismatch`).toEqual(
          placeholders(enVal),
        )
      }
    })
  }
})
