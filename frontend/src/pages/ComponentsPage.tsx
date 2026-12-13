import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/States";

const COLORS = [
  { name: "Burgundy", value: "#721F24", className: "bg-burgundy" },
  { name: "Dark Maroon", value: "#501519", className: "bg-maroon" },
  { name: "Antique Gold", value: "#C49A55", className: "bg-gold" },
  { name: "Warm Ivory", value: "#FFF8ED", className: "bg-ivory border border-soft-beige" },
  { name: "Cream", value: "#F5E8D4", className: "bg-cream" },
  { name: "Dark Brown", value: "#38251F", className: "bg-brown" },
  { name: "Warm Grey", value: "#85756A", className: "bg-warm-grey" },
  { name: "Soft Beige", value: "#E7D5BA", className: "bg-soft-beige" },
];

export function ComponentsPage() {
  return (
    <div className="container-page space-y-12 py-10">
      <header>
        <p className="text-xs uppercase tracking-[0.25em] text-gold">Design system</p>
        <h1 className="mt-2 font-serif text-3xl">Tokens & primitives</h1>
      </header>

      <section>
        <h2 className="font-serif text-xl">Colour tokens</h2>
        <div className="mt-4 grid grid-cols-2 gap-4 sm:grid-cols-4">
          {COLORS.map((color) => (
            <div key={color.name} className="surface-card overflow-hidden">
              <div className={`h-20 ${color.className}`} />
              <div className="p-3 text-xs">
                <p className="font-medium text-brown">{color.name}</p>
                <p className="text-warm-grey">{color.value}</p>
              </div>
            </div>
          ))}
        </div>
      </section>

      <section>
        <h2 className="font-serif text-xl">Typography</h2>
        <div className="mt-4 space-y-3">
          <p className="font-serif text-4xl">Heading one — Cormorant Garamond</p>
          <p className="font-serif text-3xl">Heading two</p>
          <p className="font-serif text-2xl">Heading three</p>
          <p className="text-base">
            Body copy — Inter. Guidance and reflection, never a guaranteed outcome.
          </p>
          <p className="text-sm text-warm-grey">Small / muted text.</p>
        </div>
      </section>

      <section>
        <h2 className="font-serif text-xl">Buttons & badges</h2>
        <div className="mt-4 flex flex-wrap items-center gap-3">
          <Button>Primary</Button>
          <Button variant="gold">Gold</Button>
          <Button variant="ghost">Ghost</Button>
          <Button disabled>Disabled</Button>
          <Badge>Featured</Badge>
          <Badge tone="burgundy">Ujjain special</Badge>
          <Badge tone="success">In stock</Badge>
          <Badge tone="danger">Out of stock</Badge>
        </div>
      </section>

      <section>
        <h2 className="font-serif text-xl">States</h2>
        <LoadingState />
        <EmptyState title="Nothing here yet" hint="An illustrative empty state." />
        <ErrorState message="An illustrative error state." />
      </section>
    </div>
  );
}
