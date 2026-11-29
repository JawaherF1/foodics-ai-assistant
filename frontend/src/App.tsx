import { useEffect } from "react";

import { Spinner } from "./components/ui";
import { CustomerProvider } from "./lib/customerStore";
import { navigate, usePath } from "./lib/router";
import { SessionProvider, useSession } from "./lib/session";
import AdminPage from "./pages/AdminPage";
import CartPage from "./pages/CartPage";
import HomePage from "./pages/HomePage";
import LoginPage from "./pages/LoginPage";
import OwnerPage from "./pages/OwnerPage";
import ProfilePage from "./pages/ProfilePage";
import RegisterPage from "./pages/RegisterPage";
import RestaurantPage from "./pages/RestaurantPage";
import VerifyOtpPage from "./pages/VerifyOtpPage";

const PUBLIC_PATHS = ["/login", "/register", "/verify"];

function CustomerRoutes({ path }: { path: string }) {
  const restaurantMatch = path.match(/^\/restaurants\/([0-9a-f-]{36})$/);
  if (restaurantMatch) {
    return <RestaurantPage restaurantId={restaurantMatch[1]} />;
  }
  if (path === "/cart") {
    return <CartPage />;
  }
  if (path === "/profile") {
    return <ProfilePage />;
  }
  return <HomePage />;
}

function Routes() {
  const path = usePath();
  const { user, isLoading } = useSession();
  const isPublicPath = PUBLIC_PATHS.includes(path);

  useEffect(() => {
    if (isLoading) {
      return;
    }
    if (!user && !isPublicPath) {
      navigate("/login");
    } else if (user && isPublicPath) {
      navigate("/");
    }
  }, [user, isLoading, isPublicPath]);

  if (isLoading) {
    return <Spinner />;
  }
  if (!user) {
    if (path === "/register") {
      return <RegisterPage />;
    }
    if (path === "/verify") {
      return <VerifyOtpPage />;
    }
    return <LoginPage />;
  }
  if (user.role === "restaurant") {
    return <OwnerPage />;
  }
  if (user.role === "admin") {
    return <AdminPage />;
  }
  return (
    <CustomerProvider key={user.id}>
      <CustomerRoutes path={path} />
    </CustomerProvider>
  );
}

export default function App() {
  return (
    <SessionProvider>
      <Routes />
    </SessionProvider>
  );
}
