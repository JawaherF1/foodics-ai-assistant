export type Role = "customer" | "restaurant" | "admin";

export interface SessionUser {
  id: string;
  email: string;
  full_name: string;
  role: Role;
  restaurant_id: string | null;
  gender: "male" | "female" | null;
  country_code: string | null;
  country_name: string | null;
  currency: string | null;
}

export interface Country {
  code: string;
  name: string;
  currency: string;
}

export interface Cuisine {
  id: string;
  name: string;
  icon: string | null;
}

export interface Allergen {
  id: string;
  code: string;
  name: string;
  icon: string | null;
}

export interface RestaurantCard {
  id: string;
  name: string;
  logo_url: string | null;
  cuisine_id: string;
  cuisine_name: string;
  cuisine_icon: string | null;
}

export interface RestaurantList {
  restaurants: RestaurantCard[];
  locked_to_restaurant_id: string | null;
}

export interface DishCard {
  id: string;
  name: string;
  description: string | null;
  price: string;
  currency: string;
  image_url: string | null;
  is_vegetarian: boolean;
  spice_level: number;
  is_available: boolean;
  restaurant_id: string;
  restaurant_name: string;
  restaurant_logo_url: string | null;
  category_name: string;
  allergen_codes: string[];
  allergy_warnings: string[];
  reason?: string | null;
}

export interface ExplorePage {
  dishes: DishCard[];
  has_more: boolean;
}

export interface RestaurantMenu {
  restaurant: RestaurantCard;
  categories: { name: string; dishes: DishCard[] }[];
}

export interface CartItem {
  id: string;
  dish_id: string;
  dish_name: string;
  unit_price: string;
  quantity: number;
  modification_note: string | null;
  image_url: string | null;
  allergy_warnings: string[];
}

export interface Cart {
  id: string | null;
  restaurant_id: string | null;
  restaurant_name: string | null;
  restaurant_logo_url: string | null;
  currency: string | null;
  notes: string | null;
  items: CartItem[];
  subtotal: string;
}

export interface PlacedOrder {
  id: string;
  total: string;
  currency: string;
  placed_at: string;
}

export interface PastOrder {
  id: string;
  status: string;
  total: string;
  currency: string;
  notes: string | null;
  placed_at: string | null;
  restaurant_name: string;
  restaurant_logo_url: string | null;
  items: { dish_name: string; quantity: number; unit_price: string; modification_note: string | null }[];
}

export interface Preference {
  id: string;
  type: "allergy" | "like" | "dislike" | "diet" | "budget";
  value: string;
  source: "chat" | "form";
  created_at: string;
  allergen_code: string | null;
  allergen_name: string | null;
  allergen_icon: string | null;
}

export interface ChatReply {
  conversation_id: string;
  reply: string;
  dishes: DishCard[];
  allergy_warnings: string[];
  cart_changed: boolean;
  preferences_changed: boolean;
  is_fallback: boolean;
}

export interface ChatHistoryMessage {
  role: "user" | "assistant";
  content: string;
  created_at: string;
  dishes: DishCard[];
  allergy_warnings: string[];
}

export interface ChatHistory {
  conversation_id: string | null;
  messages: ChatHistoryMessage[];
}

export interface OwnerRestaurant {
  id: string;
  name: string;
  logo_url: string | null;
  cuisine_name: string;
  country_code: string;
  currency: string;
  categories: string[];
  dishes: DishCard[];
}

export interface OwnerDishDetail {
  id: string;
  name: string;
  description: string | null;
  category_name: string;
  price: string;
  image_url: string | null;
  is_vegetarian: boolean;
  spice_level: number;
  allows_modification: boolean;
  is_available: boolean;
  ingredients: { name: string; is_removable: boolean; allergen_codes: string[] }[];
}

export interface KnownIngredient {
  name: string;
  allergen_codes: string[];
}

export interface NewDishPayload {
  name: string;
  description: string | null;
  category_name: string;
  price: string;
  image_url: string | null;
  is_vegetarian: boolean;
  spice_level: number;
  allows_modification: boolean;
  ingredients: { name: string; is_removable: boolean; allergen_codes: string[] }[];
}

export interface TraceSummary {
  replies: number;
  avg_latency_ms: string | null;
  p95_latency_ms: string | null;
  prompt_tokens: number;
  completion_tokens: number;
  cost_usd: string;
  safety_flagged_replies: number;
  safety_rejections: number;
  replies_with_errors: number;
  fallback_replies: number;
}

export interface Overview {
  days: number;
  traces: TraceSummary;
  daily: { day: string; replies: number; avg_latency_ms: string | null; cost_usd: string; safety_rejections: number; errors: number }[];
  business: { currency: string; orders: number; average_bill: string; revenue: string }[];
}

export interface AgentSettingsView {
  agent: string;
  model: string;
  temperature: string | null;
  top_p: string | null;
  max_tokens: number | null;
  summaries_count: number;
  updated_by: "admin" | "manager";
  updated_at: string;
}

export interface PromptView {
  name: string;
  content: string | null;
  history: { sha: string; author: string; committed_at: string; message: string }[];
}

export interface AdminRestaurant {
  id: string;
  name: string;
  logo_url: string | null;
  country_code: string;
  cuisine_name: string;
  dish_count: number;
  order_count: number;
  owner_emails: string[];
}

export type ManagerResult = Record<string, string>;

export interface ManagerReport {
  report_id: string;
  started_at: string;
  finished_at: string;
  decision: string;
  reasons: string[];
  alerts: string[];
  change_summary?: string;
  research?: string;
  cost_usd: number;
  metrics?: Record<"train" | "holdout", Record<"current" | "changed", Record<string, number>>>;
}
