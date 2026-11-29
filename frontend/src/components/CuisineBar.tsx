import type { Cuisine } from "../api/types";
import { Icon } from "./ui";

interface CuisineBarProps {
  cuisines: Cuisine[];
  selectedId: string | null;
  onSelect: (cuisineId: string | null) => void;
}

function CuisineButton({ label, icon, isSelected, onClick }: { label: string; icon: string; isSelected: boolean; onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={isSelected}
      className={`shrink-0 w-20 py-2 rounded-lg flex flex-col items-center gap-1 text-caption-1 font-bold transition-colors
        ${isSelected ? "bg-primary-400 text-white" : "bg-white text-gray-900 hover:bg-primary-tint border border-gray-200"}`}
    >
      <Icon name={icon} className="text-title-3" />
      <span className="truncate max-w-full px-1">{label}</span>
    </button>
  );
}

export default function CuisineBar({ cuisines, selectedId, onSelect }: CuisineBarProps) {
  return (
    <nav aria-label="أنواع المطاعم" className="flex gap-2 overflow-x-auto pb-2">
      <CuisineButton label="الكل" icon="fa-solid fa-border-all" isSelected={selectedId === null} onClick={() => onSelect(null)} />
      {cuisines.map((cuisine) => (
        <CuisineButton
          key={cuisine.id}
          label={cuisine.name}
          icon={cuisine.icon ?? "fa-solid fa-utensils"}
          isSelected={selectedId === cuisine.id}
          onClick={() => onSelect(cuisine.id)}
        />
      ))}
    </nav>
  );
}
