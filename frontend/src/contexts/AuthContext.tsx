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

import React, { createContext, useContext, useEffect, useState } from 'react';

interface IAPUser {
  email: string;
  uid: string;
  email_verified: boolean;
}

interface AuthContextType {
  user: IAPUser | null;
  loading: boolean;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<IAPUser | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    // Check for IAP authentication
    const checkIAPAuth = async () => {
      try {
        const response = await fetch('/api/auth/whoami');
        const data = await response.json();

        if (data.authenticated && data.iap_authenticated) {
          setUser(data.user);
        }
      } catch (error) {
        console.error('Error checking IAP auth:', error);
      } finally {
        setLoading(false);
      }
    };

    checkIAPAuth();
  }, []);

  const value = {
    user,
    loading,
  };

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  );
};
