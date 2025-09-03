'use client';

import { Button } from '@/components/ui/button';
import { useAuth } from '@/contexts/AuthContext';
import { LogIn } from 'lucide-react';

export function LoginButton() {
  const { signInWithGoogle } = useAuth();

  return (
    <Button 
      onClick={signInWithGoogle}
      variant="outline"
      className="flex items-center gap-2"
    >
      <LogIn className="w-4 h-4" />
      Sign in with Google
    </Button>
  );
}