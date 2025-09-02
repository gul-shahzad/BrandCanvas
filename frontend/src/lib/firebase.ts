import { initializeApp } from "firebase/app";
import { getAuth, GoogleAuthProvider } from "firebase/auth";
import { getAnalytics } from "firebase/analytics";

const firebaseConfig = {
  apiKey: "AIzaSyAyO0m7Y--erAeihG4SIZP2bIAnxRTJrtw",
  authDomain: "brand-aligner-2.firebaseapp.com",
  projectId: "brand-aligner-2",
  storageBucket: "brand-aligner-2.firebasestorage.app",
  messagingSenderId: "313505496677",
  appId: "1:313505496677:web:1422a0780c55f84bffd08c",
  measurementId: "G-7LY5S8TQRJ"
};

const app = initializeApp(firebaseConfig);
export const auth = getAuth(app);
export const googleProvider = new GoogleAuthProvider();
export const analytics = typeof window !== 'undefined' ? getAnalytics(app) : null;