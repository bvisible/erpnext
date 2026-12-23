import { lazy, Suspense, useEffect } from 'react' //// Neoffice — Suspense: our page below
import { BrowserRouter, Navigate, Route, Routes } from 'react-router'
import { FrappeProvider } from 'frappe-react-sdk'
import { Toaster } from '@/components/ui/sonner'
import BankReconciliation from '@/pages/BankReconciliation'
import BankStatementImporterContainer from '@/pages/BankStatementImporterContainer'
import { TooltipProvider } from './components/ui/tooltip'
import { LucideProvider } from 'lucide-react'
import { ThemeProvider } from './components/ui/theme-provider'
//// Neoffice — added: the menu of Neoffice beside the screen, and the screen framed in a tab of the desk
import { NeofficeScreen } from './components/NeoCockpitBridge'
import DeskBridge from './lib/deskBridge'
import { outerWindow } from './lib/embedded'

const BankStatementImporter = lazy(() => import('@/pages/BankStatementImporter'))
const ViewBankStatementImportLog = lazy(() => import('@/pages/ViewBankStatementImportLog'))
//// Neoffice — added: the reconciliation of the payments of ONE customer or supplier with its invoices
const PartyReconciliation = lazy(() => import('@/pages/PartyReconciliation'))

function App() {
	useEffect(() => {
		// Check if user is logged in by checking the Cookie "user_id"
		// In Frappe, unauthenticated users are "Guest"
		const userId = document.cookie?.split('; ').find(row => row.startsWith('user_id='))?.split('=')[1]?.trim()
		const isLoggedIn = userId !== 'Guest'

		if (!isLoggedIn) {
			if (import.meta.env.DEV) {
				return
			}
			// Redirect to Frappe login page
			//// Neoffice — framed in the desk, the login replaces the desk, not the frame
			outerWindow().location.href = '/login?redirect-to=/banking'
			return
		}
	}, [])

	return (
		<LucideProvider
			strokeWidth={1.5}
		>
			<TooltipProvider>
				<FrappeProvider
					swrConfig={{
						errorRetryCount: 2
					}}
					socketPort={import.meta.env.VITE_SOCKET_PORT}
					siteName={window.frappe?.boot?.sitename ?? import.meta.env.VITE_SITE_NAME}>
					<ThemeProvider
						defaultTheme={window.frappe?.boot?.desk_theme ?? "Automatic"}
					>
						{window.frappe?.boot?.user?.name && window.frappe?.boot?.user?.name !== 'Guest' &&
							<BrowserRouter basename={import.meta.env.VITE_BASE_NAME ? `/${import.meta.env.VITE_BASE_NAME}` : ''}>
								{/* //// Neoffice — DeskBridge: the tabs of the desk move the frame. NeofficeScreen: our menu around the routes */}
								<DeskBridge />
								<NeofficeScreen>
								<Routes>
									<Route index element={<BankReconciliation />} />
									<Route path="/statement-importer" element={<BankStatementImporterContainer />}>
										<Route index element={<BankStatementImporter />} />
										<Route path=":id" element={<ViewBankStatementImportLog />} />
									</Route>
									{/* //// Neoffice — added: the bank files (a tab of the first page) and the reconciliation by party, each at its own address */}
									<Route path="/statement-imports" element={<BankReconciliation initialTab="Bank Files" />} />
									<Route path="/party-reconciliation" element={<Suspense><PartyReconciliation /></Suspense>} />
									<Route path="*" element={<Navigate to="/" />} />
								</Routes>
								</NeofficeScreen>{/* //// Neoffice — closes the one above */}
							</BrowserRouter>
						}
						<Toaster richColors />
					</ThemeProvider>
				</FrappeProvider>
			</TooltipProvider>
		</LucideProvider>
	)
}

export default App
