import {
  type ReactNode,
  createContext,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react"

import { api, configureAuth, setAccessToken, setRefreshToken } from "@/lib/api"
import type { Me, TokenResponse } from "@/types"

const ACCESS_KEY = "boq.access_token"
const REFRESH_KEY = "boq.refresh_token"

function persistSession(tokens: TokenResponse): void {
  localStorage.setItem(ACCESS_KEY, tokens.access_token)
  localStorage.setItem(REFRESH_KEY, tokens.refresh_token)
  setAccessToken(tokens.access_token)
  setRefreshToken(tokens.refresh_token)
}

function clearSession(): void {
  localStorage.removeItem(ACCESS_KEY)
  localStorage.removeItem(REFRESH_KEY)
  setAccessToken(null)
  setRefreshToken(null)
}

interface AuthContextValue {
  me: Me | null
  loading: boolean
  login: (email: string, password: string) => Promise<void>
  logout: () => void
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Me | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    // Persist rotated tokens (refresh-on-401), and drop to the login screen if a refresh fails.
    configureAuth({
      onSessionRefreshed: persistSession,
      onSessionExpired: () => {
        clearSession()
        setMe(null)
      },
    })

    const access = localStorage.getItem(ACCESS_KEY)
    if (!access) {
      setLoading(false)
      return
    }
    setAccessToken(access)
    setRefreshToken(localStorage.getItem(REFRESH_KEY))
    api
      .me()
      .then(setMe)
      .catch(clearSession)
      .finally(() => setLoading(false))
  }, [])

  const value = useMemo<AuthContextValue>(() => {
    return {
      me,
      loading,
      login: async (email: string, password: string) => {
        const tokens = await api.login(email, password)
        persistSession(tokens)
        setMe(await api.me())
      },
      logout: () => {
        clearSession()
        setMe(null)
      },
    }
  }, [me, loading])

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error("useAuth must be used within AuthProvider")
  return ctx
}
