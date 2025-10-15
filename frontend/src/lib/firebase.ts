import { initializeApp } from "firebase/app";
import { getAuth, GoogleAuthProvider } from "firebase/auth";
import { getAnalytics } from "firebase/analytics";

const firebaseConfig = {
  apiKey: "AIzaSyDs1gb5XlkYwYRk-sFty0HOLdkb1AISSdk",
  authDomain: "brand-canvas-004.firebaseapp.com",
  projectId: "brand-canvas-004",
  storageBucket: "brand-canvas-004.firebasestorage.app",
  messagingSenderId: "605726011445",
  appId: "1:605726011445:web:37f00aecd984f9ec24c17c",
  measurementId: ""
};

const app = initializeApp(firebaseConfig);
export const auth = getAuth(app);
export const googleProvider = new GoogleAuthProvider();
export const analytics = typeof window !== 'undefined' ? getAnalytics(app) : null;
