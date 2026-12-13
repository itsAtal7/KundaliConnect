import { useEffect } from "react";

import { AppRoutes } from "@/routes/AppRoutes";
import { useAuthStore } from "@/store/auth";

export default function App() {
  const bootstrap = useAuthStore((state) => state.bootstrap);

  useEffect(() => {
    void bootstrap();
  }, [bootstrap]);

  return <AppRoutes />;
}
