import axios, { AxiosError, type InternalAxiosRequestConfig } from "axios";

export type Role = "SUPER_ADMIN" | "ASTROLOGER" | "CUSTOMER";

export interface PaginationMeta {
  page: number;
  page_size: number;
  total_items: number;
  total_pages: number;
}

export interface Envelope<T> {
  success: true;
  message: string;
  data: T;
  meta?: PaginationMeta;
}

export interface Category {
  id: string;
  name: string;
  slug: string;
  description: string;
  parent: { id: string; name: string; slug: string } | null;
  sort_order: number;
  is_ujjain_special: boolean;
  is_active: boolean;
}

export interface CategoryNode {
  id: string;
  name: string;
  slug: string;
  description: string;
  is_ujjain_special: boolean;
  children: CategoryNode[];
}

export interface ProductImage {
  id: string;
  image_url: string;
  alt_text: string;
  is_primary: boolean;
  sort_order: number;
}

export interface ProductSummary {
  id: string;
  name: string;
  slug: string;
  sku: string;
  category: { id: string; name: string; slug: string };
  price: string;
  discount_price: string | null;
  effective_price: string;
  stock_status: "in_stock" | "out_of_stock";
  rating_avg: string | null;
  rating_count: number;
  is_active: boolean;
  is_featured: boolean;
  is_ujjain_special: boolean;
  primary_image: string | null;
  secondary_image: string | null;
  image_count: number;
}

export interface ProductReview {
  id: string;
  rating: number;
  title: string;
  body: string;
  reviewer_name: string;
  verified_purchase: boolean;
  created_at: string;
}

export interface AstrologerReview {
  id: string;
  rating: number;
  title: string;
  body: string;
  reviewer_name: string;
  created_at: string;
}

export interface MyAstrologerReview {
  id: string;
  rating: number;
  title: string;
  body: string;
  status: string;
  created_at: string;
}

export interface ReviewSummary {
  rating_avg: string | null;
  rating_count: number;
  breakdown: Record<string, number>;
}

export interface ProductDetail extends ProductSummary {
  short_description: string;
  description: string;
  material: string;
  size_text: string;
  weight_grams: string | null;
  usage_instructions: string;
  traditional_significance: string;
  whats_included: string;
  gst_rate: string;
  stock_quantity: number;
  images: ProductImage[];
  reviews: ProductReview[];
  review_summary: ReviewSummary;
  related: ProductSummary[];
}

export interface ConsultationCategory {
  id: string;
  name: string;
  slug: string;
  short_description: string;
  description: string;
  icon: string;
  sort_order: number;
}

export interface AstrologerSummary {
  id: string;
  display_name: string;
  slug: string;
  photo_url: string;
  experience_years: number;
  languages: string[];
  specialisations: string[];
  consultation_modes: string[];
  rating_avg: string | null;
  rating_count: number;
  is_accepting_bookings: boolean;
}

export interface ConsultationService {
  id: string;
  title: string;
  slug: string;
  description: string;
  mode: "VIDEO" | "PHONE" | "REPORT";
  duration_minutes: number;
  price: string;
  currency: string;
  preparation_instructions: string;
  category: ConsultationCategory;
  astrologer: AstrologerSummary;
  is_active: boolean;
}

export interface AstrologerDetail extends AstrologerSummary {
  bio: string;
  public_email: string;
  whatsapp: string;
  timezone: string;
  services: ConsultationService[];
  categories: { id: string; name: string; slug: string }[];
  min_price: string | null;
}

export interface Slot {
  id: string;
  starts_at: string;
  ends_at: string;
  label: string;
  date: string;
}

export interface PaymentIntent {
  id: string;
  payment_number: string;
  status: string;
  amount: string;
  currency: string;
  configured: boolean;
  key_id: string;
  gateway_order_id: string | null;
  message: string;
}

export interface BookingSummary {
  id: string;
  booking_number: string;
  status: string;
  service_title_snapshot: string;
  category_name_snapshot: string;
  mode: string;
  starts_at: string;
  starts_at_ist: string;
  timezone: string;
  total_amount: string;
  currency: string;
  astrologer: AstrologerSummary;
  payment_status: string | null;
  created_at: string;
}

export interface BookingDetail extends BookingSummary {
  service_id: string;
  astrologer_price_snapshot: string;
  platform_fee_snapshot: string;
  contact_name: string;
  contact_email: string;
  contact_whatsapp: string;
  preparation_instructions_snapshot: string;
  meeting_link: string;
  hold_expires_at: string | null;
  reschedule_count: number;
  cancel_reason: string;
  completed_at: string | null;
  report_available: boolean;
  report_download_url: string | null;
  viewer_can_manage: boolean;
  viewer_can_reschedule: boolean;
  updated_at: string;
  payment?: PaymentIntent;
}

export interface FaqItem {
  id: string;
  group: string;
  question: string;
  answer: string;
  sort_order: number;
}

export interface FaqGroup {
  group: string;
  label: string;
  items: FaqItem[];
}

export interface LegalPagePageData {
  slug: string;
  title: string;
  version: string;
  effective_date: string | null;
  reviewed_by_legal: boolean;
  content: string;
  legal_review_pending: boolean;
  updated_at: string;
}

export interface PublicSettings {
  site_name: string;
  tagline: string;
  support_email: string;
  support_phone: string;
  whatsapp_number: string;
  instagram_url: string;
  address: string;
  booking_hold_minutes: number;
  consultation_cancel_hours: number;
  hero_title: string;
  hero_subtitle: string;
  trust_stats: Record<string, unknown>;
}

let accessToken: string | null = null;

export function setAccessToken(token: string | null): void {
  accessToken = token;
}

export function apiErrorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const payload = error.response?.data as { message?: string } | undefined;
    if (payload?.message) {
      return payload.message;
    }
  }
  return "Something went wrong. Please try again.";
}

export const api = axios.create({
  baseURL: "/api/v1",
  withCredentials: true,
});

api.interceptors.request.use((config) => {
  if (accessToken) {
    config.headers.Authorization = `Bearer ${accessToken}`;
  }
  return config;
});

interface RetriableConfig extends InternalAxiosRequestConfig {
  _retry?: boolean;
}

let refreshInFlight: Promise<string> | null = null;

async function refreshAccessToken(): Promise<string> {
  const response = await axios.post("/api/v1/auth/refresh/", null, {
    withCredentials: true,
  });
  const token: string = response.data.data.access;
  setAccessToken(token);
  return token;
}

api.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const config = error.config as RetriableConfig | undefined;
    const status = error.response?.status;
    const url = config?.url ?? "";
    const isAuthCall = url.includes("/auth/login") || url.includes("/auth/refresh");

    if (status === 401 && config && !config._retry && !isAuthCall) {
      config._retry = true;
      try {
        refreshInFlight = refreshInFlight ?? refreshAccessToken().finally(() => {
          refreshInFlight = null;
        });
        const token = await refreshInFlight;
        config.headers.Authorization = `Bearer ${token}`;
        return api.request(config);
      } catch {
        setAccessToken(null);
      }
    }
    return Promise.reject(error);
  },
);

export interface PoojaCategory {
  id: string;
  name: string;
  slug: string;
  description: string;
  sort_order: number;
}

export interface PoojaServiceSummary {
  id: string;
  name: string;
  slug: string;
  category: PoojaCategory;
  astrologer: AstrologerSummary | null;
  price: string;
  discount_price: string | null;
  effective_price: string;
  duration_text: string;
  performed_at: string;
  image_url: string;
  is_active: boolean;
  is_ujjain_special: boolean;
  sort_order: number;
}

export interface PoojaServiceDetail extends PoojaServiceSummary {
  what_it_is: string;
  traditional_significance: string;
  suitable_for: string;
  inclusions: string[];
  what_customer_receives: string;
  proof_policy: string;
  gallery: string[];
  disclaimer: string;
}

export interface PoojaUpdate {
  id: string;
  status_snapshot: string;
  title: string;
  note: string;
  proof_available: boolean;
  proof_download_url: string | null;
  proof_original_name: string;
  created_by_name: string;
  created_at: string;
}

export interface CartLine {
  id: string;
  product_id: string;
  name: string;
  slug: string;
  image_url: string;
  quantity: number;
  unit_price: string;
  added_price: string;
  line_total: string;
  platform_fee: string;
  available_stock: number;
  price_changed: boolean;
  stock_warning: boolean;
  is_available: boolean;
}

export interface CartPayload {
  items: CartLine[];
  item_count: number;
  subtotal: string;
  platform_fee_total: string;
  shipping_total: string;
  grand_total: string;
  currency: string;
}

export interface OrderItem {
  id: string;
  product_id: string | null;
  product_name_snapshot: string;
  sku_snapshot: string;
  product_slug_snapshot: string;
  unit_price_snapshot: string;
  quantity: number;
  line_total: string;
  platform_fee_snapshot: string;
  gst_rate_snapshot: string;
  image_url_snapshot: string;
  owner_name_snapshot: string;
  can_review: boolean;
  review_status: string | null;
}

export interface OrderRefund {
  id: string;
  refund_number: string;
  payment_number: string;
  amount: string;
  currency: string;
  reason: string;
  status: string;
  method: string;
  gateway_refund_id: string;
  processed_at: string | null;
  created_at: string;
}

export interface OrderShipment {
  carrier: string;
  awb: string;
  tracking_url: string;
  status: string;
  shipped_at: string | null;
  delivered_at: string | null;
  expected_delivery: string | null;
  events: unknown[];
}

export interface OrderDetail {
  id: string;
  order_number: string;
  status: string;
  payment_status: string;
  grand_total: string;
  currency: string;
  item_count: number;
  created_at: string;
  placed_at: string | null;
  contact_email: string;
  contact_phone: string;
  subtotal: string;
  discount_total: string;
  shipping_total: string;
  platform_fee_total: string;
  tax_total: string;
  shipping_address_snapshot: Record<string, string>;
  customer_note: string;
  cancelled_at: string | null;
  cancel_reason: string;
  items: OrderItem[];
  shipment: OrderShipment | null;
  history: { from_status: string; to_status: string; note: string; created_at: string }[];
  refunds: OrderRefund[];
  invoice_available: boolean;
  viewer_can_cancel: boolean;
  viewer_can_return: boolean;
  updated_at: string;
  payment?: PaymentIntent;
}

export interface AppNotification {
  id: string;
  type: string;
  title: string;
  body: string;
  data: Record<string, unknown>;
  is_read: boolean;
  read_at: string | null;
  created_at: string;
}

export interface NotificationPreference {
  email_enabled: boolean;
  whatsapp_enabled: boolean;
  updated_at: string;
}

export interface ConversationSummary {
  id: string;
  subject: string;
  customer: { id: string; full_name: string };
  astrologer: { id: string; display_name: string; slug: string; photo_url: string };
  consultation_booking_id: string | null;
  last_message_at: string | null;
  unread_count: number;
  last_message: {
    id: string;
    body: string;
    message_type: string;
    sender_id: string | null;
    created_at: string;
  } | null;
  counterpart_is_online: boolean;
  counterpart_last_seen_at: string | null;
  is_locked: boolean;
  created_at: string;
}

export interface ChatAttachment {
  id: string;
  original_name: string;
  content_type: string;
  size_bytes: number;
  download_url: string | null;
  created_at: string;
}

export interface ChatMessage {
  id: string;
  conversation_id: string;
  sender_id: string | null;
  sender_name: string;
  body: string;
  message_type: "TEXT" | "ATTACHMENT" | "SYSTEM";
  attachment: ChatAttachment | null;
  read_at: string | null;
  delivered_at: string | null;
  created_at: string;
  client_id: string;
  is_mine: boolean;
}

export interface DashboardRecentOrder {
  id: string;
  order_number: string;
  status: string;
  payment_status: string;
  grand_total: string;
  placed_at: string | null;
}

export interface DashboardRecentConsultation {
  id: string;
  booking_number: string;
  service: string;
  astrologer: string;
  status: string;
  starts_at: string;
  total_amount: string;
}

export interface DashboardRecentPooja {
  id: string;
  booking_number: string;
  service: string;
  status: string;
  preferred_date: string;
  confirmed_date: string | null;
  total_amount: string;
}

export interface DashboardData {
  role: "SUPER_ADMIN" | "ASTROLOGER" | "CUSTOMER";
  generated_at: string;
  profile?: {
    id?: string;
    full_name?: string;
    display_name?: string;
    email?: string;
    verification_status?: string;
    rating_avg?: string | null;
    rating_count?: number;
    is_email_verified?: boolean;
  };
  orders?: {
    total: number;
    open?: number;
    active?: number;
    delivered?: number;
    awaiting_payment?: number;
  };
  consultations?: {
    total: number;
    upcoming?: number;
    completed?: number;
    by_status?: Record<string, number>;
  };
  pooja?: { total: number; upcoming?: number; completed?: number };
  payments?: { captured: string; refunded: string; net?: string };
  catalogue?: {
    products: number;
    low_stock: number;
    astrologers?: number;
    pending_astrologers?: number;
    customers?: number;
  };
  reviews?: { pending: number; approved?: number };
  enquiries?: { new: number };
  conversations?: { active: number };
  messages?: { conversations: number; unread: number };
  notifications?: { unread: number };
  addresses?: { count: number };
  recent_orders?: DashboardRecentOrder[];
  recent_consultations?: DashboardRecentConsultation[];
  recent_pooja?: DashboardRecentPooja[];
  recent_payments?: {
    id: string;
    payment_number: string;
    purpose: string;
    status: string;
    amount: string;
    method: string;
    created_at: string;
  }[];
  recent_notifications?: {
    id: string;
    type: string;
    title: string;
    is_read: boolean;
    created_at: string;
  }[];
  recent_conversations?: {
    id: string;
    customer: string;
    subject: string;
    unread: number;
    last_message_at: string | null;
  }[];
  recent_audit?: {
    id: string;
    action: string;
    entity_type: string;
    actor: string | null;
    created_at: string;
  }[];
}

export interface PoojaBookingDetail {
  id: string;
  booking_number: string;
  status: string;
  service_name_snapshot: string;
  category_name_snapshot: string;
  preferred_date: string;
  confirmed_date: string | null;
  venue: string;
  total_amount: string;
  currency: string;
  payment_status: string | null;
  assigned_astrologer: AstrologerSummary | null;
  created_at: string;
  service_id: string;
  astrologer_price_snapshot: string;
  platform_fee_snapshot: string;
  contact_name: string;
  contact_email: string;
  contact_whatsapp: string;
  sankalp: { devotee_name?: string; gotra?: string };
  birth_details: Record<string, string | boolean | null>;
  special_instructions: string;
  completed_at: string | null;
  cancel_reason: string;
  updates: PoojaUpdate[];
  viewer_can_manage: boolean;
  viewer_can_cancel: boolean;
  updated_at: string;
  payment?: PaymentIntent;
}
