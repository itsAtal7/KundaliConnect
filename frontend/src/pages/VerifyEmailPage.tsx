import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { api, apiErrorMessage } from "@/lib/api";

type State = "loading" | "success" | "error";

export function VerifyEmailPage() {
  const [params] = useSearchParams();
  const token = params.get("token");
  const [state, setState] = useState<State>("loading");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!token) {
      setState("error");
      setError("This verification link is missing its token.");
      return;
    }
    let cancelled = false;
    api
      .post("/auth/verify-email/", { token })
      .then(() => {
        if (!cancelled) setState("success");
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setState("error");
          setError(apiErrorMessage(err));
        }
      });
    return () => {
      cancelled = true;
    };
  }, [token]);

  return (
    <div className="container-page flex justify-center py-16">
      <div className="surface-card w-full max-w-md p-8 text-center">
        {state === "loading" ? (
          <>
            <h1 className="font-serif text-2xl">Verifying your email…</h1>
            <p className="mt-3 text-sm text-warm-grey">This only takes a moment.</p>
          </>
        ) : null}

        {state === "success" ? (
          <>
            <h1 className="font-serif text-3xl text-maroon">Email verified</h1>
            <p className="mt-3 text-sm text-brown/80">
              Your email is verified. You can now log in and book a consultation.
            </p>
            <Link
              to="/login"
              className="mt-6 inline-flex text-sm font-medium text-burgundy underline decoration-gold/60 underline-offset-4"
            >
              Continue to login
            </Link>
          </>
        ) : null}

        {state === "error" ? (
          <>
            <h1 className="font-serif text-3xl text-maroon">Verification failed</h1>
            <p className="mt-3 text-sm text-brown/80">
              {error ?? "This verification link is invalid or has expired."}
            </p>
            <Link
              to="/login"
              className="mt-6 inline-flex text-sm font-medium text-burgundy underline decoration-gold/60 underline-offset-4"
            >
              Back to login
            </Link>
          </>
        ) : null}
      </div>
    </div>
  );
}
