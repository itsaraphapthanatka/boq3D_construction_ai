import { useEffect, useState } from "react"

type Theme = "light" | "dark"

const STORAGE_KEY = "boq.theme"

function readInitial(): Theme {
  const saved = localStorage.getItem(STORAGE_KEY)
  if (saved === "light" || saved === "dark") return saved
  return window.matchMedia?.("(prefers-color-scheme: dark)").matches ? "dark" : "light"
}

function apply(theme: Theme): void {
  document.documentElement.classList.toggle("dark", theme === "dark")
}

/** Apply the persisted/system theme as early as possible (called from main, avoids a flash). */
export function initTheme(): void {
  apply(readInitial())
}

export function useTheme(): { theme: Theme; toggle: () => void } {
  const [theme, setTheme] = useState<Theme>(readInitial)
  useEffect(() => {
    apply(theme)
    localStorage.setItem(STORAGE_KEY, theme)
  }, [theme])
  return { theme, toggle: () => setTheme((t) => (t === "dark" ? "light" : "dark")) }
}
