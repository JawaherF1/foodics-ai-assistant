import { ReactNode, useState } from "react";

import type { ChatReply, DishCard } from "../api/types";
import { useCustomer } from "../lib/customerStore";
import { navigate } from "../lib/router";
import AllergyBar from "./AllergyBar";
import ChatPanel from "./ChatPanel";
import QuantityControl from "./QuantityControl";
import Header from "./Header";
import { Icon, WarningBanner } from "./ui";

const CUSTOMER_LINKS = [{ label: "حسابي", path: "/profile", icon: "fa-solid fa-user" }];

interface CustomerLayoutProps {
  children: ReactNode;
  restaurantId?: string | null;
}

export default function CustomerLayout({ children, restaurantId = null }: CustomerLayoutProps) {
  const { cart, notice, showNotice, refreshCart, refreshPreferences, showChatSuggestions, addToCart, quantityInCart } = useCustomer();
  const [isChatOpen, setIsChatOpen] = useState(false);
  const cartCount = cart?.items.reduce((total, item) => total + item.quantity, 0) ?? 0;

  function handleReply(reply: ChatReply, prompt: string) {
    if (reply.cart_changed) {
      refreshCart().catch(console.error);
    }
    if (reply.preferences_changed) {
      refreshPreferences().catch(console.error);
    }
    if (reply.dishes.length > 0) {
      showChatSuggestions({ prompt, dishes: reply.dishes });
      if (!restaurantId) {
        navigate("/");
      }
    }
  }

  function handleDishClick(dish: DishCard) {
    setIsChatOpen(false);
    navigate(`/restaurants/${dish.restaurant_id}`);
    if (quantityInCart(dish.id) === 0 && dish.is_available) {
      addToCart(dish).catch(console.error);
    }
  }

  return (
    <div className="min-h-screen bg-gray-100">
      <Header cartCount={cartCount} links={CUSTOMER_LINKS} />
      <AllergyBar />

      <div className="max-w-container mx-auto px-4 py-6 lg:grid lg:grid-cols-[1fr_22rem] lg:gap-6">
        <main className="flex flex-col gap-4 min-w-0">
          {notice && (
            <div className="flex items-start gap-2">
              <div className="flex-1">
                <WarningBanner>{notice}</WarningBanner>
              </div>
              <button type="button" onClick={() => showNotice(null)} aria-label="إغلاق" className="h-8 w-8 text-gray-600">
                <Icon name="fa-solid fa-xmark" />
              </button>
            </div>
          )}
          {children}
        </main>

        <aside
          className={`${isChatOpen ? "fixed inset-0 z-30 bg-gray-1000/40 p-3 flex" : "hidden"}
                      lg:static lg:flex lg:bg-transparent lg:p-0 lg:sticky lg:top-24 lg:h-[calc(100vh-8rem)]`}
        >
          <div className="w-full flex flex-col gap-2">
            <button
              type="button"
              onClick={() => setIsChatOpen(false)}
              className="lg:hidden self-end h-10 px-3 rounded-lg bg-white text-footnote font-bold"
            >
              <Icon name="fa-solid fa-xmark" /> إغلاق
            </button>
            <ChatPanel
              title="مساعد الطلبات"
              placeholder="اسألني عن أي طبق، مثلًا: أبي برجر حار بأقل من 40"
              restaurantId={restaurantId}
              onReply={handleReply}
              onDishClick={handleDishClick}
              renderDishAction={(dish) => <QuantityControl dish={dish} compact />}
            />
          </div>
        </aside>
      </div>

      <button
        type="button"
        onClick={() => setIsChatOpen(true)}
        className="lg:hidden fixed bottom-4 end-4 z-20 h-14 w-14 rounded-full bg-primary-400 text-white shadow-lg text-title-3"
        aria-label="افتح المساعد"
      >
        <Icon name="fa-solid fa-comments" />
      </button>
    </div>
  );
}
