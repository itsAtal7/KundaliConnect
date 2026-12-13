import { Button } from "./Button";

export function LoadingState({ label = "Loading…" }: { label?: string }) {
  return (
    <div role="status" aria-live="polite" className="flex items-center gap-3 py-12 text-warm-grey">
      <span className="h-4 w-4 animate-spin rounded-full border-2 border-gold border-t-transparent" />
      <span className="text-sm">{label}</span>
    </div>
  );
}

export function EmptyState({ title, hint }: { title: string; hint?: string }) {
  return (
    <div className="surface-card my-8 px-6 py-12 text-center">
      <p className="font-serif text-xl text-maroon">{title}</p>
      {hint ? <p className="mt-2 text-sm text-warm-grey">{hint}</p> : null}
    </div>
  );
}

export function ErrorState({
  message = "Something went wrong.",
  onRetry,
}: {
  message?: string;
  onRetry?: () => void;
}) {
  return (
    <div role="alert" className="surface-card my-8 px-6 py-10 text-center">
      <p className="font-serif text-xl text-maroon">We could not load this page</p>
      <p className="mt-2 text-sm text-warm-grey">{message}</p>
      {onRetry ? (
        <Button variant="ghost" className="mt-4" onClick={onRetry}>
          Try again
        </Button>
      ) : null}
    </div>
  );
}
