import { useState } from "react";
import { useLocation } from "react-router-dom";

interface WhatsAppFloatProps {
  phoneNumber?: string;
  defaultMessage?: string;
}

export function WhatsAppFloat({
  phoneNumber = "+919876543210",
  defaultMessage = "Hari Om! I would like to inquire about astrology consultation and pooja services.",
}: WhatsAppFloatProps) {
  const [isOpen, setIsOpen] = useState(false);
  const { pathname } = useLocation();

  // The messages page has its own composer; the floating button covers it.
  if (!phoneNumber || pathname.startsWith("/messages")) return null;

  const encodedMsg = encodeURIComponent(defaultMessage);
  const waUrl = `https://wa.me/${phoneNumber.replace(/[^0-9]/g, "")}?text=${encodedMsg}`;

  return (
    <div className="fixed bottom-6 right-6 z-50 flex flex-col items-end">
      {isOpen && (
        <div className="mb-3 max-w-xs rounded-xl border border-gold/30 bg-ivory p-4 shadow-xl text-brown text-xs animate-fadeIn">
          <div className="flex justify-between items-center pb-2 border-b border-soft-beige">
            <span className="font-serif font-semibold text-maroon text-sm">
              Kundali Connect Support
            </span>
            <button
              onClick={() => setIsOpen(false)}
              className="text-warm-grey hover:text-burgundy text-base"
              aria-label="Close message"
            >
              ×
            </button>
          </div>
          <p className="mt-2 text-brown/80">
            Have questions about consultations, poojas, or remedies? Chat directly with our team in Ujjain.
          </p>
          <a
            href={waUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="mt-3 inline-flex w-full items-center justify-center gap-2 rounded-md bg-[#25D366] py-2 font-medium text-white shadow-xs hover:bg-[#20ba5a] transition-colors"
          >
            Start WhatsApp Chat
          </a>
        </div>
      )}

      <button
        onClick={() => setIsOpen(!isOpen)}
        className="flex h-14 w-14 items-center justify-center rounded-full bg-[#25D366] text-white shadow-lg transition-transform hover:scale-105 active:scale-95 focus:outline-hidden focus:ring-2 focus:ring-[#25D366] focus:ring-offset-2"
        aria-label="Contact us on WhatsApp"
        title="Chat on WhatsApp"
      >
        <svg className="h-7 w-7 fill-current" viewBox="0 0 24 24">
          <path d="M12.012 2c-5.506 0-9.989 4.478-9.99 9.984 0 1.764.459 3.486 1.333 5.002L2 22l5.127-1.337c1.464.798 3.119 1.218 4.88 1.219h.005c5.506 0 9.989-4.478 9.99-9.985.001-2.668-1.034-5.176-2.919-7.062C17.198 3.036 14.686 2 12.012 2zm0 18.25c-1.545 0-3.057-.416-4.372-1.2l-.313-.186-3.25.849.866-3.167-.205-.326c-.863-1.373-1.318-2.966-1.318-4.606 0-4.664 3.794-8.458 8.458-8.458 2.26 0 4.385.881 5.983 2.48 1.597 1.598 2.477 3.724 2.476 5.984 0 4.665-3.794 8.459-8.458 8.459z" />
        </svg>
      </button>
    </div>
  );
}
