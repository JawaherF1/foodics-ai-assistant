import { useCallback, useEffect, useRef, useState } from "react";

import { ApiError } from "../api/client";
import { catalogApi, exploreApi } from "../api/endpoints";
import type { Cuisine, DishCard, RestaurantList } from "../api/types";
import CuisineBar from "../components/CuisineBar";
import CustomerLayout from "../components/CustomerLayout";
import DishCardView from "../components/DishCardView";
import { Button, EmptyState, ErrorBanner, Icon, Spinner } from "../components/ui";
import { useCustomer } from "../lib/customerStore";
import { navigate } from "../lib/router";

// Six rows of three on desktop; more loads as the customer scrolls.
const FIRST_PAGE_SIZE = 18;
const NEXT_PAGE_SIZE = 12;

function useExploreFeed(reloadKey: string | null | undefined) {
  const [dishes, setDishes] = useState<DishCard[]>([]);
  const [hasMore, setHasMore] = useState(true);
  const [isLoading, setIsLoading] = useState(false);
  const loadingRef = useRef(false);
  // Server offset: counts every dish received, including ones the customer rejected afterwards.
  const offsetRef = useRef(0);

  const loadMore = useCallback(async () => {
    if (loadingRef.current) return;
    loadingRef.current = true;
    setIsLoading(true);
    const offset = offsetRef.current;
    try {
      const page = await exploreApi.page(offset, offset === 0 ? FIRST_PAGE_SIZE : NEXT_PAGE_SIZE);
      offsetRef.current = offset + page.dishes.length;
      setDishes((current) => [...current, ...page.dishes.filter((dish) => !current.some((existing) => existing.id === dish.id))]);
      setHasMore(page.has_more);
    } catch {
      setHasMore(false);
    } finally {
      loadingRef.current = false;
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    offsetRef.current = 0;
    setDishes([]);
    setHasMore(true);
    loadMore();
  }, [reloadKey, loadMore]);

  return { dishes, setDishes, hasMore, isLoading, loadMore };
}

export default function HomePage() {
  const { cart, chatSuggestions, showChatSuggestions } = useCustomer();
  const [cuisines, setCuisines] = useState<Cuisine[]>([]);
  const [selectedCuisineId, setSelectedCuisineId] = useState<string | null>(null);
  const [restaurantList, setRestaurantList] = useState<RestaurantList | null>(null);
  const [error, setError] = useState<string | null>(null);
  const feed = useExploreFeed(cart?.id);
  const sentinelRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    catalogApi.cuisines().then(setCuisines).catch(console.error);
  }, []);

  useEffect(() => {
    setError(null);
    catalogApi
      .restaurants(selectedCuisineId)
      .then(setRestaurantList)
      .catch((loadError) => setError(loadError instanceof ApiError ? loadError.message : "تعذّر تحميل المطاعم."));
  }, [selectedCuisineId, cart?.restaurant_id]);

  useEffect(() => {
    const sentinel = sentinelRef.current;
    if (!sentinel || !feed.hasMore) return;
    const observer = new IntersectionObserver((entries) => {
      if (entries[0].isIntersecting) feed.loadMore();
    }, { rootMargin: "400px" });
    observer.observe(sentinel);
    return () => observer.disconnect();
  }, [feed.hasMore, feed.loadMore, feed.dishes.length]);

  async function handleReject(dish: DishCard) {
    feed.setDishes((current) => current.filter((candidate) => candidate.id !== dish.id));
    await exploreApi.reject(dish.id).catch(console.error);
  }

  const isLocked = Boolean(restaurantList?.locked_to_restaurant_id);

  return (
    <CustomerLayout>
      <section aria-label="المطاعم" className="flex flex-col gap-3">
        <h1 className="text-title-2 font-bold text-gray-1000">المطاعم</h1>
        {isLocked ? (
          <p className="rounded-lg bg-primary-tint text-primary-500 text-footnote px-3 py-2">
            <Icon name="fa-solid fa-lock" /> سلتك من مطعم واحد، لذلك نعرض هذا المطعم فقط. أفرغ السلة لتتصفح بقية المطاعم.
          </p>
        ) : (
          <CuisineBar cuisines={cuisines} selectedId={selectedCuisineId} onSelect={setSelectedCuisineId} />
        )}
        <ErrorBanner message={error} />
        {!restaurantList && !error && <Spinner />}
        {restaurantList && restaurantList.restaurants.length === 0 && (
          <EmptyState icon="fa-solid fa-store-slash" title="لا توجد مطاعم بهذا النوع في دولتك" />
        )}
        <div className="grid grid-cols-2 sm:grid-cols-3 xl:grid-cols-4 gap-4">
          {restaurantList?.restaurants.map((restaurant) => (
            <button
              key={restaurant.id}
              type="button"
              onClick={() => navigate(`/restaurants/${restaurant.id}`)}
              className="bg-white rounded-lg shadow-sm border border-gray-200 p-4 flex flex-col items-center gap-2 hover:shadow-lg transition-shadow"
            >
              {restaurant.logo_url ? (
                <img src={restaurant.logo_url} alt="" className="w-20 h-20 object-contain" loading="lazy" />
              ) : (
                <Icon name={restaurant.cuisine_icon} className="text-large-title text-gray-400" />
              )}
              <span className="text-body font-bold text-gray-1000 text-center">{restaurant.name}</span>
              <span className="text-caption-1 text-gray-600">
                <Icon name={restaurant.cuisine_icon} /> {restaurant.cuisine_name}
              </span>
            </button>
          ))}
        </div>
      </section>

      {chatSuggestions && (
        <section aria-label="اقتراحات المساعد" className="flex flex-col gap-3">
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-title-3 font-bold text-gray-1000">
              <Icon name="fa-solid fa-wand-magic-sparkles" className="text-primary-400" /> اقتراحات لـ "{chatSuggestions.prompt}"
            </h2>
            <Button variant="ghost" onClick={() => showChatSuggestions(null)}>إخفاء</Button>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-4">
            {chatSuggestions.dishes.map((dish) => (
              <DishCardView key={dish.id} dish={dish} showRestaurant />
            ))}
          </div>
        </section>
      )}

      {!isLocked && (
        <section aria-label="مقترح لك" className="flex flex-col gap-3">
          <h2 className="text-title-2 font-bold text-gray-1000">مقترح لك</h2>
          {feed.dishes.length === 0 && feed.isLoading && <Spinner label="نجهّز اقتراحاتك..." />}
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-4">
            {feed.dishes.map((dish) => (
              <DishCardView
                key={dish.id}
                dish={dish}
                showRestaurant
               
                onReject={handleReject}
               
              />
            ))}
          </div>
          <div ref={sentinelRef} aria-hidden="true" />
          {feed.dishes.length > 0 && feed.isLoading && <Spinner label="المزيد..." />}
          {!feed.hasMore && feed.dishes.length > 0 && (
            <p className="text-center text-caption-1 text-gray-600">وصلت لنهاية الاقتراحات</p>
          )}
        </section>
      )}
    </CustomerLayout>
  );
}
