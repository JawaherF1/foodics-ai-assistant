import { apiRequest } from "./client";
import type {
  AdminRestaurant,
  AgentSettingsView,
  Allergen,
  Cart,
  ChatHistory,
  ChatReply,
  Country,
  Cuisine,
  ExplorePage,
  KnownIngredient,
  ManagerReport,
  ManagerResult,
  NewDishPayload,
  Overview,
  OwnerDishDetail,
  OwnerRestaurant,
  PastOrder,
  PlacedOrder,
  Preference,
  PromptView,
  RestaurantList,
  RestaurantMenu,
  SessionUser,
} from "./types";

export interface RegisterPayload {
  full_name: string;
  email: string;
  password: string;
  gender: "male" | "female";
  birth_date: string;
  country_code: string;
  allergen_codes: string[];
}

export const authApi = {
  login: (email: string, password: string) => apiRequest<SessionUser>("POST", "/auth/login", { email, password }),
  logout: () => apiRequest<void>("POST", "/auth/logout"),
  me: () => apiRequest<SessionUser>("GET", "/auth/me"),
  register: (payload: RegisterPayload) =>
    apiRequest<{ email: string; otp_sent: boolean }>("POST", "/auth/register", payload),
  resendOtp: (email: string) => apiRequest<{ email: string; otp_sent: boolean }>("POST", "/auth/resend-otp", { email }),
  verifyOtp: (email: string, code: string) => apiRequest<SessionUser>("POST", "/auth/verify-otp", { email, code }),
};

export const metaApi = {
  countries: () => apiRequest<Country[]>("GET", "/meta/countries"),
  allergens: () => apiRequest<Allergen[]>("GET", "/meta/allergens"),
};

export const catalogApi = {
  cuisines: () => apiRequest<Cuisine[]>("GET", "/cuisines"),
  restaurants: (cuisineId: string | null) =>
    apiRequest<RestaurantList>("GET", cuisineId ? `/restaurants?cuisine_id=${cuisineId}` : "/restaurants"),
  menu: (restaurantId: string) => apiRequest<RestaurantMenu>("GET", `/restaurants/${restaurantId}/menu`),
};

export const cartApi = {
  get: () => apiRequest<Cart>("GET", "/cart"),
  add: (dishId: string, quantity = 1) => apiRequest<Cart>("POST", "/cart/items", { dish_id: dishId, quantity }),
  updateItem: (itemId: string, changes: { quantity?: number; modification_note?: string }) =>
    apiRequest<Cart>("PATCH", `/cart/items/${itemId}`, changes),
  removeItem: (itemId: string) => apiRequest<Cart>("DELETE", `/cart/items/${itemId}`),
  clear: () => apiRequest<Cart>("DELETE", "/cart"),
  setNotes: (notes: string) => apiRequest<Cart>("PATCH", "/cart", { notes }),
  checkout: () => apiRequest<PlacedOrder>("POST", "/cart/checkout"),
  orders: () => apiRequest<PastOrder[]>("GET", "/orders"),
};

export const preferencesApi = {
  list: () => apiRequest<Preference[]>("GET", "/me/preferences"),
  addAllergy: (allergenCode: string) =>
    apiRequest<Preference[]>("POST", "/me/preferences/allergies", { allergen_code: allergenCode }),
  deactivate: (preferenceId: string) => apiRequest<Preference[]>("POST", `/me/preferences/${preferenceId}/deactivate`),
};

export const chatApi = {
  send: (content: string, restaurantId: string | null) =>
    apiRequest<ChatReply>("POST", "/chat/messages", { content, restaurant_id: restaurantId }),
  current: () => apiRequest<ChatHistory>("GET", "/chat/current"),
  newChat: () => apiRequest<ChatHistory>("POST", "/chat/new"),
};

export const exploreApi = {
  page: (offset: number, limit: number) => apiRequest<ExplorePage>("GET", `/explore?offset=${offset}&limit=${limit}`),
  reject: (dishId: string) => apiRequest<void>("POST", `/explore/${dishId}/reject`),
};

export const ownerApi = {
  restaurant: () => apiRequest<OwnerRestaurant>("GET", "/owner/restaurant"),
  ingredients: () => apiRequest<KnownIngredient[]>("GET", "/owner/ingredients"),
  addDish: (payload: NewDishPayload) => apiRequest<OwnerRestaurant>("POST", "/owner/dishes", payload),
  dish: (dishId: string) => apiRequest<OwnerDishDetail>("GET", `/owner/dishes/${dishId}`),
  updateDish: (dishId: string, payload: NewDishPayload) => apiRequest<OwnerRestaurant>("PUT", `/owner/dishes/${dishId}`, payload),
  deleteDish: (dishId: string) => apiRequest<OwnerRestaurant>("DELETE", `/owner/dishes/${dishId}`),
  setAvailability: (dishId: string, isAvailable: boolean) =>
    apiRequest<OwnerRestaurant>("PATCH", `/owner/dishes/${dishId}/availability`, { is_available: isAvailable }),
};

export const adminApi = {
  overview: (days: number) => apiRequest<Overview>("GET", `/admin/overview?days=${days}`),
  agentSettings: () => apiRequest<AgentSettingsView[]>("GET", "/admin/agent-settings"),
  updateAgentSettings: (agent: string, settings: Omit<AgentSettingsView, "agent" | "updated_by" | "updated_at">) =>
    apiRequest<AgentSettingsView[]>("PUT", `/admin/agent-settings/${agent}`, settings),
  prompts: () => apiRequest<string[]>("GET", "/admin/prompts"),
  prompt: (name: string) => apiRequest<PromptView>("GET", `/admin/prompts/${name}`),
  savePrompt: (name: string, content: string) => apiRequest<PromptView>("PUT", `/admin/prompts/${name}`, { content }),
  rollbackPrompt: (name: string, sha: string) => apiRequest<PromptView>("POST", `/admin/prompts/${name}/rollback/${sha}`),
  cuisines: () => apiRequest<Cuisine[]>("GET", "/admin/cuisines"),
  restaurants: () => apiRequest<AdminRestaurant[]>("GET", "/admin/restaurants"),
  addRestaurant: (payload: {
    name: string;
    country_code: string;
    cuisine_id: string;
    logo_url: string | null;
    owner_name: string;
    owner_email: string;
    owner_password: string;
  }) =>
    apiRequest<AdminRestaurant[]>("POST", "/admin/restaurants", payload),
  deleteRestaurant: (id: string) => apiRequest<AdminRestaurant[]>("DELETE", `/admin/restaurants/${id}`),
  managerResults: () => apiRequest<ManagerResult[]>("GET", "/admin/manager/results"),
  managerReports: () => apiRequest<ManagerReport[]>("GET", "/admin/manager/reports"),
  managerStatus: () => apiRequest<{ is_running: boolean; last_decision: string | null }>("GET", "/admin/manager/status"),
  runManager: () => apiRequest<{ is_running: boolean; last_decision: string | null }>("POST", "/admin/manager/run"),
  managerChat: () => apiRequest<ChatHistory>("GET", "/admin/manager/chat"),
  sendManagerChat: (content: string) => apiRequest<ChatHistory>("POST", "/admin/manager/chat", { content }),
  newManagerChat: () => apiRequest<ChatHistory>("POST", "/admin/manager/chat/new"),
};
