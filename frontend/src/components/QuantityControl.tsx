import type { DishCard } from "../api/types";
import { useCustomer } from "../lib/customerStore";
import { Button, Icon } from "./ui";

interface QuantityControlProps {
  dish: DishCard;
  compact?: boolean;
}

export default function QuantityControl({ dish, compact = false }: QuantityControlProps) {
  const { addToCart, addingDishId, quantityInCart, changeQuantity } = useCustomer();
  const quantity = quantityInCart(dish.id);
  const height = compact ? "h-8" : "h-10";

  if (!dish.is_available) {
    return <Button variant="outline" disabled className={`w-full ${height}`}>غير متوفر</Button>;
  }
  if (quantity === 0) {
    return (
      <Button className={`w-full ${height}`} disabled={addingDishId === dish.id} onClick={() => addToCart(dish)}>
        {addingDishId === dish.id ? "جارٍ الإضافة..." : compact ? <><Icon name="fa-solid fa-plus" /> أضف</> : "أضف للسلة"}
      </Button>
    );
  }
  return (
    <div className={`w-full ${height} rounded-lg border-2 border-primary-400 flex items-center justify-between px-1`}>
      <button type="button" aria-label="زيادة" onClick={() => changeQuantity(dish.id, 1)}
        className="h-full px-3 text-primary-400 hover:text-primary-500">
        <Icon name="fa-solid fa-plus" />
      </button>
      <span className="text-callout font-bold text-gray-1000" aria-live="polite">{quantity}</span>
      <button type="button" aria-label={quantity === 1 ? "حذف" : "إنقاص"} onClick={() => changeQuantity(dish.id, -1)}
        className="h-full px-3 text-primary-400 hover:text-primary-500">
        <Icon name={quantity === 1 ? "fa-solid fa-trash" : "fa-solid fa-minus"} />
      </button>
    </div>
  );
}
