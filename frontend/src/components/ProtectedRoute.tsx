import { Navigate, Outlet } from "react-router-dom"

import { Spinner } from "@/components/ui/spinner"
import { useAuth } from "@/lib/auth"

export function ProtectedRoute() {
  const { me, loading } = useAuth()
  if (loading) {
    return (
      <div className="flex h-screen items-center justify-center">
        <Spinner />
      </div>
    )
  }
  if (!me) return <Navigate to="/login" replace />
  return <Outlet />
}
