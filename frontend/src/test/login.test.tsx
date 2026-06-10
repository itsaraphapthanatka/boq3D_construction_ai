import { QueryClientProvider } from "@tanstack/react-query"
import { render, screen } from "@testing-library/react"
import { MemoryRouter } from "react-router-dom"
import { describe, expect, it } from "vitest"

import { AuthProvider } from "@/lib/auth"
import { I18nProvider } from "@/lib/i18n"
import { queryClient } from "@/lib/queryClient"
import { LoginPage } from "@/pages/LoginPage"

describe("LoginPage", () => {
  it("renders the sign-in form", () => {
    render(
      <QueryClientProvider client={queryClient}>
        <I18nProvider>
          <AuthProvider>
            <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
              <LoginPage />
            </MemoryRouter>
          </AuthProvider>
        </I18nProvider>
      </QueryClientProvider>,
    )

    expect(screen.getByRole("button", { name: /sign in/i })).toBeInTheDocument()
    expect(screen.getByLabelText(/email/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/password/i)).toBeInTheDocument()
  })
})
