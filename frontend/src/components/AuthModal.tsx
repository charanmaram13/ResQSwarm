import React, { useState } from "react";
import { Lock, X } from "lucide-react";
import { isFirebaseConfigured } from "../services/firebase";

interface AuthModalProps {
  open: boolean;
  onClose: () => void;
  onSignIn: (email: string, password: string) => Promise<void>;
}

export const AuthModal: React.FC<AuthModalProps> = ({ open, onClose, onSignIn }) => {
  const [email, setEmail] = useState("commander@resqswarm.local");
  const [password, setPassword] = useState("demo-operator");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!open) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      await onSignIn(email, password);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/30 p-4"
      role="dialog"
      aria-modal="true"
      aria-label="Operator Sign In"
    >
      <div className="cmd-panel w-full max-w-md bg-white p-5 shadow-lg">
        <div className="flex items-center justify-between border-b border-[#E5E7EB] pb-3">
          <div className="flex items-center gap-2">
            <Lock className="h-4 w-4 text-[#2563EB]" />
            <h2 className="text-sm font-semibold text-[#172033]">Operator Sign In</h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded p-1 text-[#64748B] hover:bg-[#F8FAFC] hover:text-[#172033]"
            aria-label="Close modal"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <p className="mt-3 text-xs text-[#64748B]">
          {isFirebaseConfigured
            ? "Sign in with Firebase Authentication credentials to authorize dispatches."
            : "Firebase client config is not set; signing in uses a local Demo Operator session."}
        </p>

        <form onSubmit={handleSubmit} className="mt-4 space-y-3">
          <div>
            <label htmlFor="auth-email" className="mb-1 block text-xs font-medium text-[#172033]">
              Operator Email
            </label>
            <input
              id="auth-email"
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full rounded-md border border-[#E5E7EB] bg-white px-3 py-1.5 text-xs text-[#172033] focus:border-[#2563EB] focus:outline-none"
            />
          </div>
          <div>
            <label htmlFor="auth-pass" className="mb-1 block text-xs font-medium text-[#172033]">
              Password
            </label>
            <input
              id="auth-pass"
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full rounded-md border border-[#E5E7EB] bg-white px-3 py-1.5 text-xs text-[#172033] focus:border-[#2563EB] focus:outline-none"
            />
          </div>

          {error && (
            <div className="rounded border border-red-200 bg-red-50 p-2 text-xs text-red-700">
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={loading}
            className="w-full rounded-md bg-[#2563EB] px-4 py-2 text-xs font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
          >
            {loading ? "Signing In..." : "Authorize Session"}
          </button>
        </form>
      </div>
    </div>
  );
};
