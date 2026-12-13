import { Navigate, Route, Routes } from "react-router-dom";

import { RequireAuth } from "@/components/auth/RequireAuth";
import { AdminLayout } from "@/layouts/AdminLayout";
import { AstrologerLayout } from "@/layouts/AstrologerLayout";
import { CustomerLayout } from "@/layouts/CustomerLayout";
import { PublicLayout } from "@/layouts/PublicLayout";
import { ProtectedRoute } from "@/routes/ProtectedRoute";

import { AboutPage } from "@/pages/AboutPage";
import { AstrologerProfilePage as PublicAstrologerProfilePage } from "@/pages/AstrologerProfilePage";
import { AstrologersPage } from "@/pages/AstrologersPage";
import { BookingConfirmationPage } from "@/pages/BookingConfirmationPage";
import { BlogPage } from "@/pages/BlogPage";
import { BlogPostPage } from "@/pages/BlogPostPage";
import { BookingWizardPage } from "@/pages/BookingWizardPage";
import { CartPage } from "@/pages/CartPage";
import { CheckoutPage } from "@/pages/CheckoutPage";
import { ComponentsPage } from "@/pages/ComponentsPage";
import { ContactPage } from "@/pages/ContactPage";
import { DailyPanchangPage } from "@/pages/DailyPanchangPage";
import { DashboardPage } from "@/pages/DashboardPage";
import { FestivalsPage } from "@/pages/FestivalsPage";
import { MonthlyPanchangPage } from "@/pages/MonthlyPanchangPage";
import { FaqPage } from "@/pages/FaqPage";
import { HomePage } from "@/pages/HomePage";
import { LegalPageView } from "@/pages/LegalPageView";
import { LoginPage } from "@/pages/LoginPage";
import { MessagesPage } from "@/pages/MessagesPage";
import { NotFoundPage } from "@/pages/NotFoundPage";
import { NotificationsPage } from "@/pages/NotificationsPage";
import { OrderConfirmationPage } from "@/pages/OrderConfirmationPage";
import { PoojaBookingPage } from "@/pages/PoojaBookingPage";
import { PoojaBookingsPage } from "@/pages/PoojaBookingsPage";
import { PoojaConfirmationPage } from "@/pages/PoojaConfirmationPage";
import { PoojaDetailPage } from "@/pages/PoojaDetailPage";
import { PoojaPage } from "@/pages/PoojaPage";
import { ProductPage } from "@/pages/ProductPage";
import { RegisterPage } from "@/pages/RegisterPage";
import { RemediesPage } from "@/pages/RemediesPage";
import { ShopPage } from "@/pages/ShopPage";
import { ShopCategoriesPage } from "@/pages/ShopCategoriesPage";
import { UjjainSpecialsPage } from "@/pages/UjjainSpecialsPage";
import { VerifyEmailPage } from "@/pages/VerifyEmailPage";

import { AdminAstrologersPage } from "@/pages/admin/AdminAstrologersPage";
import { AdminConsultationsPage } from "@/pages/admin/AdminConsultationsPage";
import { AdminContentPage } from "@/pages/admin/AdminContentPage";
import { AdminMessagesPage } from "@/pages/admin/AdminMessagesPage";
import { AdminRefundsPage } from "@/pages/admin/AdminRefundsPage";
import { AdminReviewsPage } from "@/pages/admin/AdminReviewsPage";
import { AdminCustomersPage } from "@/pages/admin/AdminCustomersPage";
import { AdminOrdersPage } from "@/pages/admin/AdminOrdersPage";
import { AdminProductsPage } from "@/pages/admin/AdminProductsPage";
import { PoojaServicesManagementPage } from "@/pages/PoojaServicesManagementPage";
import { AdminSettingsPage } from "@/pages/admin/AdminSettingsPage";
import { AdminUsersPage } from "@/pages/admin/AdminUsersPage";
import { AvailabilityPage } from "@/pages/astrologer/AvailabilityPage";
import { AstrologerConsultationServicesPage } from "@/pages/astrologer/ConsultationsPage";
import { EarningsPage } from "@/pages/astrologer/EarningsPage";
import { AstrologerProfilePage } from "@/pages/astrologer/ProfilePage";
import { AppointmentsPage, ConsultationsPage } from "@/pages/customer/BookingsPage";
import { OrdersPage } from "@/pages/customer/OrdersPage";
import { CustomerProfilePage } from "@/pages/customer/ProfilePage";
import { AccountSettingsPage } from "@/pages/portal/SettingsPage";

export function AppRoutes() {
  return (
    <Routes>
      {/* Public website: open to guests and every signed-in role. */}
      <Route element={<PublicLayout />}>
        <Route index element={<HomePage />} />
        <Route path="about" element={<AboutPage />} />
        <Route path="remedies" element={<RemediesPage />} />
        <Route path="faq" element={<FaqPage />} />
        <Route path="blogs" element={<BlogPage />} />
        <Route path="blogs/:slug" element={<BlogPostPage />} />
        <Route path="contact" element={<ContactPage />} />
        <Route path="legal/:slug" element={<LegalPageView />} />
        <Route path="astrologers" element={<AstrologersPage />} />
        <Route path="astrologers/:slug" element={<PublicAstrologerProfilePage />} />
        <Route path="pooja" element={<PoojaPage />} />
        <Route path="pooja/:slug" element={<PoojaDetailPage />} />
        <Route
          path="pooja/:slug/book"
          element={
            <RequireAuth>
              <PoojaBookingPage />
            </RequireAuth>
          }
        />
        <Route
          path="pooja-bookings/:id/confirmation"
          element={
            <RequireAuth>
              <PoojaConfirmationPage />
            </RequireAuth>
          }
        />
        <Route
          path="book/:slug"
          element={
            <RequireAuth>
              <BookingWizardPage />
            </RequireAuth>
          }
        />
        <Route
          path="bookings/:id/confirmation"
          element={
            <RequireAuth>
              <BookingConfirmationPage />
            </RequireAuth>
          }
        />
        <Route path="shop" element={<ShopPage />} />
        <Route path="shop/categories" element={<ShopCategoriesPage />} />
        <Route path="ujjain-specials" element={<UjjainSpecialsPage />} />
        <Route path="daily-panchang" element={<DailyPanchangPage />} />
        <Route path="daily-panchang/:citySlug" element={<DailyPanchangPage />} />
        <Route path="monthly-panchang" element={<MonthlyPanchangPage />} />
        <Route path="festivals" element={<FestivalsPage />} />
        <Route path="shop/:slug" element={<ProductPage />} />
        <Route path="cart" element={<CartPage />} />
        <Route path="checkout" element={<CheckoutPage />} />
        <Route path="orders/:orderNumber/confirmation" element={<OrderConfirmationPage />} />
        <Route path="login" element={<LoginPage />} />
        <Route path="register" element={<RegisterPage />} />
        <Route path="verify-email" element={<VerifyEmailPage />} />
        <Route path="dev/components" element={<ComponentsPage />} />

        {/* Shared authenticated pages (messages, notifications for staff). */}
        <Route
          path="messages"
          element={
            <RequireAuth>
              <MessagesPage />
            </RequireAuth>
          }
        />
        <Route
          path="messages/:conversationId"
          element={
            <RequireAuth>
              <MessagesPage />
            </RequireAuth>
          }
        />
      </Route>

      {/* Customer portal: root URLs, no /customer prefix. */}
      <Route element={<ProtectedRoute allow={["CUSTOMER"]} />}>
        <Route element={<CustomerLayout />}>
          <Route path="dashboard" element={<DashboardPage />} />
          <Route path="orders" element={<OrdersPage />} />
          <Route path="appointments" element={<AppointmentsPage />} />
          <Route path="consultations" element={<ConsultationsPage />} />
          <Route path="pooja-bookings" element={<PoojaBookingsPage />} />
          <Route path="notifications" element={<NotificationsPage />} />
          <Route path="profile" element={<CustomerProfilePage />} />
          <Route path="settings" element={<AccountSettingsPage />} />
        </Route>
      </Route>

      {/* Astrologer portal. */}
      <Route element={<ProtectedRoute allow={["ASTROLOGER"]} />}>
        <Route path="astrologer" element={<AstrologerLayout />}>
          <Route index element={<Navigate to="/astrologer/dashboard" replace />} />
          <Route path="dashboard" element={<DashboardPage />} />
          <Route path="products" element={<AdminProductsPage />} />
          <Route path="orders" element={<AdminOrdersPage />} />
          <Route path="pooja" element={<PoojaServicesManagementPage />} />
          <Route path="pooja-bookings" element={<PoojaBookingsPage />} />
          <Route path="consultations" element={<AstrologerConsultationServicesPage />} />
          <Route path="consultation" element={<AdminConsultationsPage />} />
          <Route path="appointments" element={<AppointmentsPage />} />
          <Route path="earnings" element={<EarningsPage />} />
          <Route path="reviews" element={<AdminReviewsPage />} />
          <Route path="availability" element={<AvailabilityPage />} />
          <Route path="profile" element={<AstrologerProfilePage />} />
          <Route path="settings" element={<AccountSettingsPage />} />
          <Route path="notifications" element={<NotificationsPage />} />
        </Route>
      </Route>

      {/* Super Admin portal. */}
      <Route element={<ProtectedRoute allow={["SUPER_ADMIN"]} />}>
        <Route path="admin" element={<AdminLayout />}>
          <Route index element={<Navigate to="/admin/dashboard" replace />} />
          <Route path="dashboard" element={<DashboardPage />} />
          <Route path="customers" element={<AdminCustomersPage />} />
          <Route path="astrologers" element={<AdminAstrologersPage />} />
          <Route path="products" element={<AdminProductsPage />} />
          <Route path="pooja" element={<PoojaServicesManagementPage />} />
          <Route path="pooja-bookings" element={<PoojaBookingsPage />} />
          <Route path="orders" element={<AdminOrdersPage />} />
          <Route path="consultations" element={<AdminConsultationsPage />} />
          <Route path="users" element={<AdminUsersPage />} />
          <Route path="content" element={<AdminContentPage />} />
          <Route path="reviews" element={<AdminReviewsPage />} />
          <Route path="messages" element={<AdminMessagesPage />} />
          <Route path="refunds" element={<AdminRefundsPage />} />
          <Route path="settings" element={<AdminSettingsPage />} />
          <Route path="notifications" element={<NotificationsPage />} />
        </Route>
      </Route>

      {/* Old staff URLs from before the portals existed. */}
      <Route path="manage/products" element={<Navigate to="/admin/products" replace />} />
      <Route
        path="manage/consultations"
        element={<Navigate to="/admin/consultations" replace />}
      />
      <Route path="manage/*" element={<Navigate to="/admin/dashboard" replace />} />

      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}
