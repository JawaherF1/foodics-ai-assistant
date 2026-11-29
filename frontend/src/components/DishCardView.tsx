import type { DishCard } from "../api/types";
import { formatPrice } from "../lib/format";
import QuantityControl from "./QuantityControl";
import { Icon } from "./ui";

interface DishCardViewProps {
  dish: DishCard;
  onReject?: (dish: DishCard) => void;
  showRestaurant?: boolean;
}

export default function DishCardView({ dish, onReject, showRestaurant = false }: DishCardViewProps) {
  return (
    <article className="bg-white rounded-lg shadow-sm border border-gray-200 overflow-hidden flex flex-col">
      <div className="relative aspect-[4/3] bg-gray-100">
        {dish.image_url ? (
          <img src={dish.image_url} alt={dish.name} loading="lazy" className="w-full h-full object-cover" />
        ) : (
          <div className="w-full h-full flex items-center justify-center text-gray-400 text-title-1">
            <Icon name="fa-solid fa-utensils" />
          </div>
        )}
        {showRestaurant && dish.restaurant_logo_url && (
          <img
            src={dish.restaurant_logo_url}
            alt={dish.restaurant_name}
            title={dish.restaurant_name}
            className="absolute top-2 start-2 w-9 h-9 rounded-full bg-white object-contain border border-gray-200 p-0.5"
          />
        )}
      </div>

      <div className="p-3 flex flex-col gap-2 flex-1">
        <div className="flex items-start justify-between gap-2">
          <h3 className="text-body font-bold text-gray-1000">{dish.name}</h3>
          <span className="text-callout font-bold text-primary-400 whitespace-nowrap">
            {formatPrice(dish.price, dish.currency)}
          </span>
        </div>
        {showRestaurant && <p className="text-caption-1 text-gray-600">{dish.restaurant_name}</p>}
        {dish.description && <p className="text-footnote text-gray-700 line-clamp-2">{dish.description}</p>}

        <div className="flex flex-wrap gap-2 text-caption-1">
          {dish.is_vegetarian && (
            <span className="px-2 py-0.5 rounded-full bg-positive-400 text-positive-500">
              <Icon name="fa-solid fa-leaf" /> نباتي
            </span>
          )}
          {dish.spice_level > 0 && (
            <span className="px-2 py-0.5 rounded-full bg-negative-400 text-negative-500" title={`حار ${dish.spice_level}/3`}>
              {Array.from({ length: dish.spice_level }, (_, index) => (
                <Icon key={index} name="fa-solid fa-pepper-hot" />
              ))}
            </span>
          )}
        </div>

        {dish.reason && (
          <p className="text-caption-1 text-primary-500 bg-primary-tint rounded-lg px-2 py-1">
            <Icon name="fa-solid fa-wand-magic-sparkles" /> {dish.reason}
          </p>
        )}

        {dish.allergy_warnings.length > 0 && (
          <p className="text-caption-1 text-warning-600 bg-warning-400 rounded-lg px-2 py-1">
            <Icon name="fa-solid fa-triangle-exclamation" /> يحتوي على: {dish.allergy_warnings.join("، ")}
          </p>
        )}

        {onReject && (
          <button
            type="button"
            onClick={() => onReject(dish)}
            className="self-start text-caption-1 text-gray-600 hover:text-negative-500 underline underline-offset-2"
          >
            لا يناسبني
          </button>
        )}

        <div className="mt-auto pt-1">
          <QuantityControl dish={dish} />
        </div>
      </div>
    </article>
  );
}
