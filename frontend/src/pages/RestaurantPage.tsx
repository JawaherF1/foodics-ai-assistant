import { useEffect, useState } from "react";

import { ApiError } from "../api/client";
import { catalogApi } from "../api/endpoints";
import type { RestaurantMenu } from "../api/types";
import CustomerLayout from "../components/CustomerLayout";
import DishCardView from "../components/DishCardView";
import { Button, ErrorBanner, Icon, Spinner } from "../components/ui";
import { useCustomer } from "../lib/customerStore";
import { navigate } from "../lib/router";

export default function RestaurantPage({ restaurantId }: { restaurantId: string }) {
  const { preferences } = useCustomer();
  const [menu, setMenu] = useState<RestaurantMenu | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setMenu(null);
    setError(null);
    catalogApi
      .menu(restaurantId)
      .then(setMenu)
      .catch((loadError) => setError(loadError instanceof ApiError ? loadError.message : "تعذّر تحميل القائمة."));
  }, [restaurantId, preferences]);

  return (
    <CustomerLayout restaurantId={restaurantId}>
      <div>
        <Button variant="ghost" onClick={() => navigate("/")}>
          <Icon name="fa-solid fa-arrow-right" /> كل المطاعم
        </Button>
      </div>
      <ErrorBanner message={error} />
      {!menu && !error && <Spinner />}
      {menu && (
        <>
          <header className="bg-white rounded-lg shadow-sm p-4 flex items-center gap-4">
            {menu.restaurant.logo_url && (
              <img src={menu.restaurant.logo_url} alt="" className="w-16 h-16 object-contain rounded-lg" />
            )}
            <div>
              <h1 className="text-title-2 font-bold text-gray-1000">{menu.restaurant.name}</h1>
              <p className="text-footnote text-gray-600">
                <Icon name={menu.restaurant.cuisine_icon} /> {menu.restaurant.cuisine_name}
              </p>
            </div>
          </header>

          <nav aria-label="الأقسام" className="flex gap-2 overflow-x-auto pb-1">
            {menu.categories.map((category) => (
              <a
                key={category.name}
                href={`#category-${category.name}`}
                className="shrink-0 h-8 px-3 rounded-full bg-white border border-gray-200 text-caption-1 font-bold text-gray-900 inline-flex items-center hover:bg-primary-tint"
              >
                {category.name}
              </a>
            ))}
          </nav>

          {menu.categories.map((category) => (
            <section key={category.name} id={`category-${category.name}`} className="flex flex-col gap-3 scroll-mt-24">
              <h2 className="text-title-3 font-bold text-gray-1000">{category.name}</h2>
              <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-4">
                {category.dishes.map((dish) => (
                  <DishCardView key={dish.id} dish={dish} />
                ))}
              </div>
            </section>
          ))}
        </>
      )}
    </CustomerLayout>
  );
}
