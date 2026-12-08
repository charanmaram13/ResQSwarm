import { initializeApp, getApps } from "firebase/app";
import {
  getAuth,
  signInWithEmailAndPassword,
  signOut as fbSignOut,
  onIdTokenChanged,
  type Auth,
} from "firebase/auth";

export interface OperatorSession {
  uid: string;
  email: string;
  displayName: string;
  mode: "firebase" | "demo";
  token: string | null;
}

const firebaseConfig = {
  apiKey: import.meta.env.VITE_FIREBASE_API_KEY || "",
  authDomain: import.meta.env.VITE_FIREBASE_AUTH_DOMAIN || "",
  projectId: import.meta.env.VITE_FIREBASE_PROJECT_ID || "",
  storageBucket: import.meta.env.VITE_FIREBASE_STORAGE_BUCKET || "",
  messagingSenderId: import.meta.env.VITE_FIREBASE_MESSAGING_SENDER_ID || "",
  appId: import.meta.env.VITE_FIREBASE_APP_ID || "",
};

export const isFirebaseConfigured = Boolean(
  firebaseConfig.apiKey && firebaseConfig.projectId && firebaseConfig.authDomain
);

let authInstance: Auth | null = null;
if (isFirebaseConfigured) {
  const app = getApps().length ? getApps()[0] : initializeApp(firebaseConfig);
  authInstance = getAuth(app);
}

export const DEFAULT_DEMO_SESSION: OperatorSession = {
  uid: "demo-cmd-01",
  email: "commander@resqswarm.local",
  displayName: "Cmdr. A. Rao (Demo Operator)",
  mode: "demo",
  token: null,
};

export async function signInOperator(
  email: string,
  password: string
): Promise<OperatorSession> {
  if (authInstance) {
    const cred = await signInWithEmailAndPassword(authInstance, email, password);
    const token = await cred.user.getIdToken();
    return {
      uid: cred.user.uid,
      email: cred.user.email || email,
      displayName: cred.user.displayName || email.split("@")[0],
      mode: "firebase",
      token,
    };
  }
  return {
    uid: "demo-cmd-01",
    email: email || "commander@resqswarm.local",
    displayName: email ? `${email.split("@")[0]} (Demo)` : DEFAULT_DEMO_SESSION.displayName,
    mode: "demo",
    token: null,
  };
}

export async function signOutOperator(): Promise<void> {
  if (authInstance) {
    await fbSignOut(authInstance);
  }
}

export function subscribeAuth(cb: (session: OperatorSession | null) => void): () => void {
  if (!authInstance) {
    cb(DEFAULT_DEMO_SESSION);
    return () => {};
  }
  return onIdTokenChanged(authInstance, async (user) => {
    if (!user) {
      cb(null);
      return;
    }
    try {
      const token = await user.getIdToken();
      cb({
        uid: user.uid,
        email: user.email || "operator@resqswarm.local",
        displayName: user.displayName || user.email || "Firebase Operator",
        mode: "firebase",
        token,
      });
    } catch {
      cb(null);
    }
  });
}
