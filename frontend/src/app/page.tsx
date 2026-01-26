/**
 * Copyright 2025 Google LLC
 *
 * Licensed under the Apache License, Version 2.0 (the "License");
 * you may not use this file except in compliance with the License.
 * You may obtain a copy of the License at
 *
 *     http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 */

'use client';

import Link from 'next/link';
import { Button } from '@/components/ui/button';
import { ArrowRight } from 'lucide-react';
import { Logo } from '@/components/brandcanvas/logo';
import Image from 'next/image';
import { useAuth } from '@/contexts/AuthContext';

export default function Home() {
  const { user } = useAuth();

  return (
    <div className="flex flex-col min-h-screen bg-background">
      <header className="p-4 flex justify-between items-center bg-card/80 backdrop-blur-sm sticky top-0 z-20">
        <Logo />
        <div className="flex items-center gap-4">
          <Button asChild variant="ghost">
            <Link href="/dashboard">
              Go to App <ArrowRight className="ml-2 h-4 w-4" />
            </Link>
          </Button>
          {user && (
            <div className="text-sm text-muted-foreground">
              {user.email}
            </div>
          )}
        </div>
      </header>
      <main className="flex-1 flex flex-col items-center justify-center text-center p-4">
        <div className="max-w-3xl">
          <h1 className="text-5xl md:text-7xl font-headline font-bold tracking-tighter mb-4 bg-clip-text text-transparent bg-gradient-to-r from-primary via-accent to-primary">
            Welcome to Brand Canvas
          </h1>
          <p className="text-lg md:text-xl text-muted-foreground mb-8 max-w-2xl mx-auto">
            Your all-in-one solution for brand asset management. Leverage AI to
            ensure brand consistency, generate stunning visuals, and streamline
            your creative workflow. Powered by Google Cloud AI.
          </p>
          <Button size="lg" asChild className="bg-accent hover:bg-accent/90">
            <Link href="/dashboard">
              Get Started <ArrowRight className="ml-2 h-5 w-5" />
            </Link>
          </Button>
        </div>
        <div className="relative mt-16 w-full max-w-5xl">
          <div className="absolute -inset-2 rounded-lg bg-gradient-to-r from-primary to-accent opacity-75 blur"></div>
          <Image
            src="https://picsum.photos/1200/600"
            alt="Brand Canvas dashboard preview"
            data-ai-hint="dashboard application"
            width={1200}
            height={600}
            className="relative rounded-lg shadow-2xl"
          />
        </div>
      </main>
      <footer className="p-4 text-center text-sm text-muted-foreground">
        © {new Date().getFullYear()} Google. All Rights Reserved.
      </footer>
    </div>
  );
}
