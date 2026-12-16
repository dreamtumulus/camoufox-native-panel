import type { Metadata } from 'next'

import { AppShell } from '@/components/app-shell'
import { I18nProvider } from '@/components/i18n-provider'
import { LoginGate } from '@/components/login-gate'
import { ToastProvider } from '@/components/toast'
import './fonts.css'
import './globals.css'

export const metadata: Metadata = {
  title: 'Camoufox 原生版',
  description: 'Camoufox 官方原生指纹浏览器与配置管理',
}

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <I18nProvider>
          <LoginGate>
            <ToastProvider>
              <AppShell>{children}</AppShell>
            </ToastProvider>
          </LoginGate>
        </I18nProvider>
      </body>
    </html>
  )
}
