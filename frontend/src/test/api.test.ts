import { afterEach, describe, expect, it, vi } from "vitest"

import { ApiError, api, setAccessToken, setRefreshToken } from "@/lib/api"

function fetchReturning(status: number, body: unknown) {
  return vi.fn().mockResolvedValue({
    ok: status < 400,
    status,
    text: () => Promise.resolve(JSON.stringify(body)),
  })
}

afterEach(() => {
  vi.restoreAllMocks()
  setAccessToken(null)
  setRefreshToken(null)
})

describe("api client", () => {
  it("attaches the bearer token and parses JSON responses", async () => {
    setAccessToken("tok-123")
    const fetchMock = fetchReturning(200, { id: "u1", role: "admin", org_id: "o1" })
    vi.stubGlobal("fetch", fetchMock)

    const me = await api.me()

    expect(me.role).toBe("admin")
    const init = fetchMock.mock.calls[0][1] as RequestInit
    expect(init.headers).toMatchObject({ Authorization: "Bearer tok-123" })
  })

  it("raises ApiError carrying status and detail on failure", async () => {
    vi.stubGlobal("fetch", fetchReturning(401, { detail: "Invalid credentials" }))

    await expect(api.login("a@b.c", "wrong")).rejects.toBeInstanceOf(ApiError)
    await expect(api.login("a@b.c", "wrong")).rejects.toMatchObject({
      status: 401,
      message: "Invalid credentials",
    })
  })

  it("applies a rate card via POST with the rate_card_id body", async () => {
    setAccessToken("tok")
    const fetchMock = fetchReturning(200, { matched_items: 2, total_items: 3, boq: {} })
    vi.stubGlobal("fetch", fetchMock)

    const result = await api.applyRateCard("boq-1", "card-9")

    expect(result.matched_items).toBe(2)
    const url = fetchMock.mock.calls[0][0] as string
    const init = fetchMock.mock.calls[0][1] as RequestInit
    expect(url).toContain("/boqs/boq-1/apply-rate-card")
    expect(init.method).toBe("POST")
    expect(JSON.parse(init.body as string)).toEqual({ rate_card_id: "card-9" })
  })

  it("updates markup via PATCH", async () => {
    setAccessToken("tok")
    const fetchMock = fetchReturning(200, { totals: { grand_total: 0 } })
    vi.stubGlobal("fetch", fetchMock)

    await api.setMarkup("boq-1", { overhead_pct: 10, profit_pct: 8, contingency_pct: 5 })

    const url = fetchMock.mock.calls[0][0] as string
    const init = fetchMock.mock.calls[0][1] as RequestInit
    expect(url).toContain("/boqs/boq-1/markup")
    expect(init.method).toBe("PATCH")
  })

  it("refreshes the access token on a 401 and retries the request", async () => {
    setAccessToken("expired")
    setRefreshToken("refresh-abc")
    let meCalls = 0
    const fetchMock = vi.fn().mockImplementation((url: string) => {
      if (String(url).endsWith("/auth/refresh")) {
        return Promise.resolve({
          ok: true,
          status: 200,
          json: () =>
            Promise.resolve({
              access_token: "fresh",
              refresh_token: "refresh-2",
              token_type: "bearer",
              expires_in: 900,
            }),
        })
      }
      meCalls += 1
      if (meCalls === 1) {
        return Promise.resolve({ ok: false, status: 401, text: () => Promise.resolve("{}") })
      }
      return Promise.resolve({
        ok: true,
        status: 200,
        text: () => Promise.resolve(JSON.stringify({ id: "u1", role: "admin", org_id: "o1" })),
      })
    })
    vi.stubGlobal("fetch", fetchMock)

    const me = await api.me()

    expect(me.id).toBe("u1")
    expect(fetchMock.mock.calls.some((c) => String(c[0]).endsWith("/auth/refresh"))).toBe(true)
  })
})
