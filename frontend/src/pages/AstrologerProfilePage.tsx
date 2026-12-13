import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { Button, ButtonLink } from "@/components/ui/Button";
import { ErrorState, LoadingState } from "@/components/ui/States";
import { StarRating } from "@/components/ui/StarRating";
import { formatINR } from "@/lib/format";
import {
  api,
  apiErrorMessage,
  type AstrologerDetail,
  type AstrologerReview,
  type Envelope,
  type MyAstrologerReview,
  type ReviewSummary,
} from "@/lib/api";
import { useI18n, type TranslationKey } from "@/lib/i18n";
import { useAuthStore } from "@/store/auth";

const MODE_KEYS: Record<string, TranslationKey> = {
  VIDEO: "mode.video",
  PHONE: "mode.phone",
  REPORT: "mode.report",
};

export function AstrologerProfilePage() {
  const { t } = useI18n();
  const { slug = "" } = useParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const user = useAuthStore((state) => state.user);
  const [messageError, setMessageError] = useState<string | null>(null);
  const [reviewDraft, setReviewDraft] = useState({ rating: 0, title: "", body: "" });
  const [reviewMessage, setReviewMessage] = useState<string | null>(null);

  const startConversation = useMutation({
    mutationFn: async () => {
      const response = await api.post<Envelope<{ id: string }>>(
        "/conversations/start/",
        { astrologer: slug },
      );
      return response.data.data;
    },
    onSuccess: (conversation) => navigate(`/messages/${conversation.id}`),
    onError: (error) => setMessageError(apiErrorMessage(error)),
  });

  function messageAstrologer() {
    setMessageError(null);
    if (!user) {
      navigate("/login");
      return;
    }
    startConversation.mutate();
  }

  const profile = useQuery({
    queryKey: ["astrologer", slug],
    queryFn: async () => {
      const response = await api.get<Envelope<AstrologerDetail>>(`/astrologers/${slug}/`);
      return response.data.data;
    },
    retry: false,
  });

  const reviews = useQuery({
    queryKey: ["astrologer-reviews", slug],
    queryFn: async () => {
      const response = await api.get<
        Envelope<{
          summary: ReviewSummary;
          results: AstrologerReview[];
          my_review: MyAstrologerReview | null;
        }>
      >(`/astrologers/${slug}/reviews/`);
      return response.data.data;
    },
  });

  const submitReview = useMutation({
    mutationFn: async () => {
      await api.post(`/astrologers/${slug}/reviews/`, reviewDraft);
    },
    onSuccess: async () => {
      setReviewDraft({ rating: 0, title: "", body: "" });
      setReviewMessage("Thank you. Your review is awaiting moderation.");
      await queryClient.invalidateQueries({ queryKey: ["astrologer-reviews", slug] });
    },
    onError: (error) => setReviewMessage(apiErrorMessage(error)),
  });

  if (profile.isPending) {
    return (
      <div className="container-page py-16">
        <LoadingState label={t("profile.loading")} />
      </div>
    );
  }

  if (profile.isError || !profile.data) {
    return (
      <div className="container-page py-16">
        <ErrorState message={t("profile.notFound")} />
      </div>
    );
  }

  const astrologer = profile.data;
  const myReview = reviews.data?.my_review ?? null;

  return (
    <div className="container-page py-12">
      <nav className="text-sm text-warm-grey">
        <Link to="/astrologers" className="hover:text-burgundy">
          {t("profile.astrologers")}
        </Link>
        <span aria-hidden> / </span>
        <span className="text-brown">{astrologer.display_name}</span>
      </nav>

      <header className="mt-6 grid gap-8 lg:grid-cols-[1fr_2fr]">
        <div className="surface-card p-6">
          {astrologer.photo_url ? (
            <img
              src={astrologer.photo_url}
              alt={astrologer.display_name}
              className="h-24 w-24 rounded-full border border-gold/40 object-cover"
            />
          ) : (
            <div className="flex h-24 w-24 items-center justify-center rounded-full border border-gold/40 bg-cream font-serif text-4xl text-maroon">
              {astrologer.display_name.slice(0, 1)}
            </div>
          )}
          <h1 className="mt-4 font-serif text-3xl">{astrologer.display_name}</h1>
          <p className="text-sm text-warm-grey">
            {astrologer.experience_years} {t("profile.years")}
          </p>

          <dl className="mt-5 space-y-3 text-sm text-brown/80">
            <div>
              <dt className="text-warm-grey">{t("profile.languages")}</dt>
              <dd>{astrologer.languages.join(", ") || "—"}</dd>
            </div>
            <div>
              <dt className="text-warm-grey">{t("profile.modes")}</dt>
              <dd>
                {astrologer.consultation_modes
                  .map((mode) => (MODE_KEYS[mode] ? t(MODE_KEYS[mode]) : mode))
                  .join(", ")}
              </dd>
            </div>
            <div>
              <dt className="text-warm-grey">{t("profile.reviews")}</dt>
              <dd>
                {astrologer.rating_count > 0
                  ? `${astrologer.rating_avg} · ${astrologer.rating_count}`
                  : t("profile.noReviews")}
              </dd>
            </div>
            <div>
              <dt className="text-warm-grey">{t("profile.startingFrom")}</dt>
              <dd className="font-medium text-maroon">
                {astrologer.min_price ? formatINR(astrologer.min_price) : "—"}
              </dd>
            </div>
          </dl>
        </div>

        <div>
          {astrologer.bio ? (
            <p className="text-base leading-relaxed text-brown/80">{astrologer.bio}</p>
          ) : (
            <p className="text-base leading-relaxed text-brown/80">
              {astrologer.display_name} {t("profile.fallbackBio")}
            </p>
          )}

          <div className="mt-6 flex flex-wrap gap-2">
            {astrologer.specialisations.map((item) => (
              <span
                key={item}
                className="rounded-full border border-gold/40 bg-cream px-3 py-1 text-xs text-brown"
              >
                {item}
              </span>
            ))}
          </div>

          <div className="mt-6 flex flex-wrap items-center gap-3">
            <Button
              type="button"
              variant="ghost"
              onClick={messageAstrologer}
              disabled={startConversation.isPending}
            >
              {startConversation.isPending ? t("profile.openingChat") : t("profile.message")}
            </Button>
            <span className="text-xs text-warm-grey">{t("profile.messageHint")}</span>
          </div>
          {messageError ? (
            <p role="alert" className="mt-2 text-sm text-burgundy">
              {messageError}
            </p>
          ) : null}

          {!astrologer.is_accepting_bookings ? (
            <p className="mt-6 rounded-md border border-gold/50 bg-cream px-4 py-3 text-sm text-brown/80">
              {t("profile.paused")}
            </p>
          ) : null}
        </div>
      </header>

      <section className="mt-12">
        <h2 className="font-serif text-2xl">{t("profile.consultations")}</h2>
        <p className="mt-2 text-sm text-brown/80">{t("profile.pricingNote")}</p>

        <div className="mt-6 space-y-4">
          {astrologer.services.length === 0 ? (
            <div className="surface-card p-6 text-sm text-warm-grey">
              {t("profile.noServices")}
            </div>
          ) : null}

          {astrologer.services.map((service) => (
            <article
              key={service.id}
              className="surface-card flex flex-col gap-5 p-6 sm:flex-row sm:items-center sm:justify-between"
            >
              <div>
                <p className="text-xs uppercase tracking-[0.2em] text-gold">
                  {service.category.name}
                </p>
                <h3 className="mt-1 font-serif text-xl">{service.title}</h3>
                <p className="mt-1 text-sm text-warm-grey">
                  {MODE_KEYS[service.mode] ? t(MODE_KEYS[service.mode]) : service.mode}{" · "}
                  {service.duration_minutes} {t("profile.minutes")}
                </p>
                {service.description ? (
                  <p className="mt-3 max-w-2xl text-sm text-brown/80">{service.description}</p>
                ) : null}
              </div>

              <div className="shrink-0 text-left sm:text-right">
                <p className="text-2xl font-medium text-maroon">{formatINR(service.price)}</p>
                <p className="text-xs text-warm-grey">{t("profile.astrologerFee")}</p>
                {astrologer.is_accepting_bookings ? (
                  <ButtonLink to={`/book/${astrologer.slug}?service=${service.id}`} className="mt-3">
                    {t("profile.checkAvailability")}
                  </ButtonLink>
                ) : null}
              </div>
            </article>
          ))}
        </div>
      </section>

      <section className="mt-12 border-t border-soft-beige pt-8">
        <div className="flex flex-wrap items-baseline justify-between gap-3">
          <h2 className="font-serif text-2xl">Customer reviews</h2>
          {reviews.data?.summary.rating_count ? (
            <p className="text-sm text-brown/80">
              {reviews.data.summary.rating_avg} / 5 · {reviews.data.summary.rating_count} reviews
            </p>
          ) : null}
        </div>
        {reviews.isPending ? <LoadingState label="Loading reviews…" /> : null}
        {reviews.isError ? (
          <ErrorState
            message="Reviews could not be loaded."
            onRetry={() => reviews.refetch()}
          />
        ) : null}
        {reviews.data?.results.length === 0 ? (
          <p className="mt-3 text-sm text-warm-grey">No reviews yet.</p>
        ) : null}
        {reviews.data?.results.length ? (
          <ul className="mt-5 space-y-4">
            {reviews.data.results.map((review) => (
              <li key={review.id} className="surface-card p-5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="text-sm font-medium text-maroon">
                    {"★".repeat(review.rating)}
                    <span className="text-gold/40">{"★".repeat(5 - review.rating)}</span>
                  </p>
                  <p className="text-xs text-warm-grey">{review.reviewer_name}</p>
                </div>
                {review.title ? (
                  <h3 className="mt-2 font-serif text-lg">{review.title}</h3>
                ) : null}
                <p className="mt-1 text-sm leading-relaxed text-brown/90">{review.body}</p>
              </li>
            ))}
          </ul>
        ) : null}

        <div className="mt-6 max-w-2xl border-t border-soft-beige pt-5">
          <h3 className="font-serif text-xl">{myReview ? "Your review" : "Write a review"}</h3>
          {myReview ? (
            <div className="mt-4 space-y-2">
              <StarRating value={myReview.rating} readOnly />
              <p className="text-sm text-warm-grey">
                {myReview.status === "APPROVED"
                  ? "Published on your profile."
                  : myReview.status === "PENDING"
                    ? "Awaiting moderation."
                    : "This review was not published."}
              </p>
              {myReview.title ? (
                <p className="font-serif text-lg">{myReview.title}</p>
              ) : null}
              <p className="text-sm leading-relaxed text-brown/90">{myReview.body}</p>
            </div>
          ) : user?.role === "CUSTOMER" ? (
            <form
              className="mt-4 space-y-3"
              onSubmit={(event) => {
                event.preventDefault();
                setReviewMessage(null);
                submitReview.mutate();
              }}
            >
              <div className="flex flex-col gap-1 text-sm">
                <span className="text-warm-grey">Rating</span>
                <StarRating
                  value={reviewDraft.rating}
                  onChange={(rating) => setReviewDraft({ ...reviewDraft, rating })}
                />
                {reviewDraft.rating === 0 ? (
                  <span className="text-xs text-warm-grey">
                    Select a rating from 1 to 5 stars.
                  </span>
                ) : null}
              </div>
              <label className="flex flex-col gap-1 text-sm">
                <span className="text-warm-grey">Title (optional)</span>
                <input
                  maxLength={120}
                  value={reviewDraft.title}
                  onChange={(event) =>
                    setReviewDraft({ ...reviewDraft, title: event.target.value })
                  }
                  className="rounded-md border border-soft-beige bg-white px-3 py-2"
                />
              </label>
              <label className="flex flex-col gap-1 text-sm">
                <span className="text-warm-grey">Your review</span>
                <textarea
                  required
                  maxLength={2000}
                  rows={4}
                  value={reviewDraft.body}
                  onChange={(event) =>
                    setReviewDraft({ ...reviewDraft, body: event.target.value })
                  }
                  className="rounded-md border border-soft-beige bg-white px-3 py-2"
                />
              </label>
              <Button
                type="submit"
                disabled={submitReview.isPending || reviewDraft.rating === 0}
              >
                {submitReview.isPending ? "Submitting…" : "Submit review"}
              </Button>
            </form>
          ) : (
            <p className="mt-2 text-sm text-warm-grey">
              {!user ? (
                <>
                  <Link to="/login" className="text-burgundy underline">
                    Log in as a customer
                  </Link>{" "}
                  to submit a review.
                </>
              ) : (
                "Only customer accounts can submit a review."
              )}
            </p>
          )}
          {reviewMessage ? (
            <p
              role={submitReview.isError ? "alert" : "status"}
              className="mt-3 text-sm text-burgundy"
            >
              {reviewMessage}
            </p>
          ) : null}
        </div>
      </section>

      <section className="mt-12 rounded-lg border border-gold/40 bg-cream p-6">
        <h2 className="font-serif text-xl">{t("profile.beforeTitle")}</h2>
        <ul className="mt-3 space-y-2 text-sm text-brown/80">
          <li>{t("profile.before1")}</li>
          <li>{t("profile.before2")}</li>
          <li>{t("profile.before3")}</li>
          <li>{t("profile.before4")}</li>
        </ul>
      </section>
    </div>
  );
}
