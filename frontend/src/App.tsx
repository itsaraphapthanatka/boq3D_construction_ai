import { QueryClientProvider } from "@tanstack/react-query"
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom"

import { Layout } from "@/components/Layout"
import { ProcurementLayout } from "@/components/ProcurementLayout"
import { ProjectLayout } from "@/components/ProjectLayout"
import { ProtectedRoute } from "@/components/ProtectedRoute"
import { AuthProvider } from "@/lib/auth"
import { I18nProvider } from "@/lib/i18n"
import { queryClient } from "@/lib/queryClient"
import { BoqPage } from "@/pages/BoqPage"
import { CostControlPage } from "@/pages/CostControlPage"
import { DashboardPage } from "@/pages/DashboardPage"
import { LoginPage } from "@/pages/LoginPage"
import { ModelPage } from "@/pages/ModelPage"
import { ProjectsPage } from "@/pages/ProjectsPage"
import { RateCardsPage } from "@/pages/RateCardsPage"
import { RfqPage } from "@/pages/RfqPage"
import { SuppliersPage } from "@/pages/SuppliersPage"
import { TwinPage } from "@/pages/TwinPage"
import { InventoryItemsPage } from "@/pages/inventory/ItemsPage"
import { InventoryStockPage } from "@/pages/inventory/StockPage"
import { InventoryWarehousesPage } from "@/pages/inventory/WarehousesPage"
import { ProjectAssistantPage } from "@/pages/project/AssistantPage"
import { ProjectBoqsPage } from "@/pages/project/BoqsPage"
import { ProjectCostPage } from "@/pages/project/CostPage"
import { ProjectModelsPage } from "@/pages/project/ModelsPage"
import { ProjectOverviewPage } from "@/pages/project/OverviewPage"
import { ProjectProcurementPage } from "@/pages/project/ProcurementPage"
import { ProcurementClaimsPage } from "@/pages/project/procurement/ClaimsPage"
import { ProcurementInvoicesPage } from "@/pages/project/procurement/InvoicesPage"
import { ProcurementOrdersPage } from "@/pages/project/procurement/OrdersPage"
import { ProcurementReceiptsPage } from "@/pages/project/procurement/ReceiptsPage"

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <I18nProvider>
        <AuthProvider>
          <BrowserRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
            <Routes>
              <Route path="/login" element={<LoginPage />} />
              <Route element={<ProtectedRoute />}>
                <Route element={<Layout />}>
                  <Route path="/" element={<Navigate to="/projects" replace />} />
                  <Route path="/dashboard" element={<DashboardPage />} />
                  <Route path="/projects" element={<ProjectsPage />} />
                  <Route path="/rate-cards" element={<RateCardsPage />} />
                  <Route path="/suppliers" element={<SuppliersPage />} />
                  <Route path="/inventory" element={<Navigate to="/inventory/stock" replace />} />
                  <Route path="/inventory/stock" element={<InventoryStockPage />} />
                  <Route path="/inventory/items" element={<InventoryItemsPage />} />
                  <Route path="/inventory/warehouses" element={<InventoryWarehousesPage />} />
                  {/* Project workspace with sub-pages */}
                  <Route path="/projects/:projectId" element={<ProjectLayout />}>
                    <Route index element={<ProjectOverviewPage />} />
                    <Route path="models" element={<ProjectModelsPage />} />
                    <Route path="boq" element={<ProjectBoqsPage />} />
                    <Route path="cost" element={<ProjectCostPage />} />
                    <Route path="procurement" element={<ProcurementLayout />}>
                      <Route index element={<ProjectProcurementPage />} />
                      <Route path="orders" element={<ProcurementOrdersPage />} />
                      <Route path="receipts" element={<ProcurementReceiptsPage />} />
                      <Route path="invoices" element={<ProcurementInvoicesPage />} />
                      <Route path="claims" element={<ProcurementClaimsPage />} />
                    </Route>
                    <Route path="twin" element={<TwinPage />} />
                    <Route path="ai" element={<ProjectAssistantPage />} />
                  </Route>
                  <Route path="/models/:modelId" element={<ModelPage />} />
                  <Route path="/boqs/:boqId" element={<BoqPage />} />
                  <Route path="/cost-controls/:costControlId" element={<CostControlPage />} />
                  <Route path="/rfqs/:rfqId" element={<RfqPage />} />
                </Route>
              </Route>
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </BrowserRouter>
        </AuthProvider>
      </I18nProvider>
    </QueryClientProvider>
  )
}
