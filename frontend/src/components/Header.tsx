import { navigate } from "../lib/router";
import { useSession } from "../lib/session";
import { Icon, Wordmark } from "./ui";

interface HeaderProps {
  cartCount?: number;
  links?: { label: string; path: string; icon: string }[];
}

export default function Header({ cartCount, links = [] }: HeaderProps) {
  const { user, logout } = useSession();

  async function handleLogout() {
    await logout();
    navigate("/login");
  }

  return (
    <header className="bg-white shadow-sm sticky top-0 z-20">
      <div className="max-w-container mx-auto px-4 h-16 flex items-center gap-4">
        <button type="button" onClick={() => navigate("/")} aria-label="الرئيسية">
          <Wordmark />
        </button>
        {user?.country_name && (
          <span className="hidden sm:inline-flex items-center gap-1 text-caption-1 text-gray-600 bg-gray-100 rounded-full px-3 py-1">
            <Icon name="fa-solid fa-location-dot" /> {user.country_name}
          </span>
        )}

        <nav className="ms-auto flex items-center gap-1">
          {links.map((link) => (
            <button
              key={link.path}
              type="button"
              onClick={() => navigate(link.path)}
              className="h-10 px-3 rounded-lg text-footnote font-bold text-gray-900 hover:bg-gray-100 inline-flex items-center gap-2"
            >
              <Icon name={link.icon} />
              <span className="hidden md:inline">{link.label}</span>
            </button>
          ))}
          {cartCount !== undefined && (
            <button
              type="button"
              onClick={() => navigate("/cart")}
              className="relative h-10 px-3 rounded-lg text-footnote font-bold text-gray-900 hover:bg-gray-100 inline-flex items-center gap-2"
              aria-label={`السلة (${cartCount})`}
            >
              <Icon name="fa-solid fa-basket-shopping" />
              <span className="hidden md:inline">السلة</span>
              {cartCount > 0 && (
                <span className="min-w-5 h-5 px-1 rounded-full bg-primary-400 text-white text-caption-2 font-bold inline-flex items-center justify-center">
                  {cartCount}
                </span>
              )}
            </button>
          )}
          <button
            type="button"
            onClick={handleLogout}
            className="h-10 px-3 rounded-lg text-footnote font-bold text-gray-700 hover:bg-gray-100 inline-flex items-center gap-2"
          >
            <Icon name="fa-solid fa-arrow-right-from-bracket" />
            <span className="hidden md:inline">خروج</span>
          </button>
        </nav>
      </div>
    </header>
  );
}
