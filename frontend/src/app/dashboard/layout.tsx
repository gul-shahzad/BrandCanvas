'use client';

import type { ReactNode } from 'react';
import {
  SidebarProvider,
  Sidebar,
  SidebarInset,
  SidebarRail,
} from '@/components/ui/sidebar';
import { SidebarNav } from '@/components/brandforge/sidebar-nav';
import { Header } from '@/components/brandforge/header';
import { AuthGuard } from '@/components/auth/AuthGuard';

export default function DashboardLayout({ children }: { children: ReactNode }) {
  const isSidebarOpen = true;

  return (
    <AuthGuard>
      <SidebarProvider defaultOpen={isSidebarOpen}>
        <Sidebar>
          <SidebarNav />
        </Sidebar>
        <SidebarRail />
        <SidebarInset>
          <div className="flex h-screen flex-col">
            <Header />
            <main className="flex-1 overflow-y-auto p-4 md:p-6 lg:p-8">
              {children}
            </main>
          </div>
        </SidebarInset>
      </SidebarProvider>
    </AuthGuard>
  );
}
