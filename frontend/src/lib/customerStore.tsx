import { createContext, ReactNode, useCallback, useContext, useEffect, useState } from "react";

import { ApiError } from "../api/client";
import { cartApi, metaApi, preferencesApi } from "../api/endpoints";
import type { Allergen, Cart, DishCard, Preference } from "../api/types";

interface ChatSuggestions {
  prompt: string;
  dishes: DishCard[];
}

interface CustomerState {
  cart: Cart | null;
  preferences: Preference[];
  allergens: Allergen[];
  chatSuggestions: ChatSuggestions | null;
  notice: string | null;
  addingDishId: string | null;
  refreshCart: () => Promise<void>;
  setCart: (cart: Cart) => void;
  refreshPreferences: () => Promise<void>;
  setPreferences: (preferences: Preference[]) => void;
  addToCart: (dish: DishCard) => Promise<void>;
  quantityInCart: (dishId: string) => number;
  changeQuantity: (dishId: string, delta: number) => Promise<void>;
  showChatSuggestions: (suggestions: ChatSuggestions | null) => void;
  showNotice: (message: string | null) => void;
}

const CustomerContext = createContext<CustomerState | null>(null);

export function CustomerProvider({ children }: { children: ReactNode }) {
  const [cart, setCart] = useState<Cart | null>(null);
  const [preferences, setPreferences] = useState<Preference[]>([]);
  const [allergens, setAllergens] = useState<Allergen[]>([]);
  const [chatSuggestions, showChatSuggestions] = useState<ChatSuggestions | null>(null);
  const [notice, showNotice] = useState<string | null>(null);
  const [addingDishId, setAddingDishId] = useState<string | null>(null);

  const refreshCart = useCallback(async () => setCart(await cartApi.get()), []);
  const refreshPreferences = useCallback(async () => setPreferences(await preferencesApi.list()), []);

  useEffect(() => {
    refreshCart().catch(console.error);
    refreshPreferences().catch(console.error);
    metaApi.allergens().then(setAllergens).catch(console.error);
  }, [refreshCart, refreshPreferences]);

  const addToCart = useCallback(async (dish: DishCard) => {
    setAddingDishId(dish.id);
    showNotice(null);
    try {
      setCart(await cartApi.add(dish.id));
    } catch (error) {
      showNotice(error instanceof ApiError ? error.message : "تعذّرت الإضافة إلى السلة.");
    } finally {
      setAddingDishId(null);
    }
  }, []);

  const quantityInCart = useCallback(
    (dishId: string) => cart?.items.find((item) => item.dish_id === dishId)?.quantity ?? 0,
    [cart],
  );

  const changeQuantity = useCallback(
    async (dishId: string, delta: number) => {
      const item = cart?.items.find((cartItem) => cartItem.dish_id === dishId);
      if (!item) return;
      showNotice(null);
      try {
        const nextQuantity = item.quantity + delta;
        setCart(nextQuantity <= 0 ? await cartApi.removeItem(item.id) : await cartApi.updateItem(item.id, { quantity: nextQuantity }));
      } catch (error) {
        showNotice(error instanceof ApiError ? error.message : "تعذّر تحديث الكمية.");
      }
    },
    [cart],
  );

  return (
    <CustomerContext.Provider
      value={{
        cart,
        preferences,
        allergens,
        chatSuggestions,
        notice,
        addingDishId,
        refreshCart,
        setCart,
        refreshPreferences,
        setPreferences,
        addToCart,
        quantityInCart,
        changeQuantity,
        showChatSuggestions,
        showNotice,
      }}
    >
      {children}
    </CustomerContext.Provider>
  );
}

export function useCustomer(): CustomerState {
  const state = useContext(CustomerContext);
  if (!state) {
    throw new Error("useCustomer must be used inside CustomerProvider");
  }
  return state;
}
