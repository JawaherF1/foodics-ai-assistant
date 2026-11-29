import { FormEvent, useEffect, useState } from "react";

import { ApiError } from "../api/client";
import { metaApi, ownerApi } from "../api/endpoints";
import type { Allergen, KnownIngredient, OwnerDishDetail, OwnerRestaurant } from "../api/types";
import ChatPanel from "../components/ChatPanel";
import Header from "../components/Header";
import Tabs from "../components/Tabs";
import { Button, ErrorBanner, Field, Icon, inputClassName, Spinner } from "../components/ui";
import { formatPrice } from "../lib/format";

type OwnerTab = "menu" | "form" | "assistant";

interface IngredientDraft {
  name: string;
  is_removable: boolean;
  allergen_codes: string[];
}

const EMPTY_INGREDIENT: IngredientDraft = { name: "", is_removable: false, allergen_codes: [] };

interface DishFormProps {
  restaurant: OwnerRestaurant;
  allergens: Allergen[];
  editing: OwnerDishDetail | null;
  onSaved: (restaurant: OwnerRestaurant, message: string) => void;
  onCancel: () => void;
}

function DishForm({ restaurant, allergens, editing, onSaved, onCancel }: DishFormProps) {
  const [knownIngredients, setKnownIngredients] = useState<KnownIngredient[]>([]);
  const [name, setName] = useState(editing?.name ?? "");
  const [description, setDescription] = useState(editing?.description ?? "");
  const [categoryName, setCategoryName] = useState(editing?.category_name ?? restaurant.categories[0] ?? "");
  const [price, setPrice] = useState(editing ? String(Number(editing.price)) : "");
  const [imageUrl, setImageUrl] = useState(editing?.image_url ?? "");
  const [isVegetarian, setIsVegetarian] = useState(editing?.is_vegetarian ?? false);
  const [spiceLevel, setSpiceLevel] = useState(editing?.spice_level ?? 0);
  const [allowsModification, setAllowsModification] = useState(editing?.allows_modification ?? true);
  const [ingredients, setIngredients] = useState<IngredientDraft[]>(
    editing?.ingredients.length ? editing.ingredients : [{ ...EMPTY_INGREDIENT }],
  );
  const [error, setError] = useState<string | null>(null);
  const [isSaving, setIsSaving] = useState(false);

  useEffect(() => {
    ownerApi.ingredients().then(setKnownIngredients).catch(console.error);
  }, []);

  function updateIngredient(index: number, changes: Partial<IngredientDraft>) {
    setIngredients((current) => current.map((ingredient, position) => (position === index ? { ...ingredient, ...changes } : ingredient)));
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    const filledIngredients = ingredients.filter((ingredient) => ingredient.name.trim());
    if (!name.trim() || !categoryName.trim() || !price || filledIngredients.length === 0) {
      setError("أدخل الاسم والقسم والسعر ومكونًا واحدًا على الأقل.");
      return;
    }
    const payload = {
      name: name.trim(),
      description: description.trim() || null,
      category_name: categoryName.trim(),
      price,
      image_url: imageUrl.trim() || null,
      is_vegetarian: isVegetarian,
      spice_level: spiceLevel,
      allows_modification: allowsModification,
      ingredients: filledIngredients.map((ingredient) => ({ ...ingredient, name: ingredient.name.trim() })),
    };
    setIsSaving(true);
    try {
      const updated = editing ? await ownerApi.updateDish(editing.id, payload) : await ownerApi.addDish(payload);
      onSaved(updated, editing ? `تم تعديل ${payload.name}.` : `تمت إضافة ${payload.name}.`);
    } catch (saveError) {
      setError(saveError instanceof ApiError ? saveError.message : "تعذّر حفظ الطبق.");
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="bg-white rounded-lg shadow-sm p-4 flex flex-col gap-4 max-w-3xl">
      <h2 className="text-title-3 font-bold">{editing ? `تعديل: ${editing.name}` : "طبق جديد"}</h2>
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <Field id="dish-name" label="اسم الطبق" value={name} onChange={(event) => setName(event.target.value)} />
        <div>
          <label htmlFor="dish-category" className="block mb-2 text-body font-bold">القسم</label>
          <input id="dish-category" list="owner-categories" value={categoryName} onChange={(event) => setCategoryName(event.target.value)} className={inputClassName} />
          <datalist id="owner-categories">
            {restaurant.categories.map((category) => <option key={category} value={category} />)}
          </datalist>
        </div>
        <Field id="dish-price" label={`السعر (${restaurant.currency})`} type="number" min="0" step="0.05" dir="ltr" value={price} onChange={(event) => setPrice(event.target.value)} />
        <Field id="dish-image" label="رابط الصورة (اختياري)" type="url" dir="ltr" value={imageUrl} onChange={(event) => setImageUrl(event.target.value)} />
      </div>
      <div>
        <label htmlFor="dish-description" className="block mb-2 text-body font-bold">الوصف</label>
        <textarea id="dish-description" rows={2} value={description} onChange={(event) => setDescription(event.target.value)}
          className="w-full p-2 rounded-lg border border-gray-500 text-footnote focus:outline-none focus:border-primary-400" />
      </div>
      <div className="flex flex-wrap items-center gap-6">
        <label className="inline-flex items-center gap-2 text-footnote font-bold">
          <input type="checkbox" checked={isVegetarian} onChange={(event) => setIsVegetarian(event.target.checked)} /> نباتي
        </label>
        <label className="inline-flex items-center gap-2 text-footnote font-bold">
          <input type="checkbox" checked={allowsModification} onChange={(event) => setAllowsModification(event.target.checked)} /> يقبل التعديل (بدون مكوّن)
        </label>
        <label className="inline-flex items-center gap-2 text-footnote font-bold">
          درجة الحار
          <select value={spiceLevel} onChange={(event) => setSpiceLevel(Number(event.target.value))} className={`${inputClassName} w-20 h-9`}>
            {[0, 1, 2, 3].map((level) => <option key={level} value={level}>{level}</option>)}
          </select>
        </label>
      </div>

      <fieldset className="flex flex-col gap-3">
        <legend className="mb-2 text-body font-bold">المكونات ومسببات الحساسية</legend>
        <datalist id="known-ingredients">
          {knownIngredients.map((ingredient) => <option key={ingredient.name} value={ingredient.name} />)}
        </datalist>
        {ingredients.map((ingredient, index) => {
          const known = knownIngredients.find((candidate) => candidate.name === ingredient.name.trim());
          return (
            <div key={index} className="rounded-lg border border-gray-200 p-3 flex flex-col gap-2">
              <div className="flex gap-2 items-center">
                <input list="known-ingredients" value={ingredient.name} placeholder="اسم المكوّن"
                  onChange={(event) => updateIngredient(index, { name: event.target.value })} className={inputClassName} aria-label="اسم المكوّن" />
                <label className="shrink-0 inline-flex items-center gap-1 text-caption-1">
                  <input type="checkbox" checked={ingredient.is_removable} onChange={(event) => updateIngredient(index, { is_removable: event.target.checked })} />
                  يمكن إزالته
                </label>
                <button type="button" aria-label="حذف المكوّن" onClick={() => setIngredients((current) => current.filter((_, position) => position !== index))}
                  className="shrink-0 h-8 w-8 text-gray-600 hover:text-negative-500">
                  <Icon name="fa-solid fa-xmark" />
                </button>
              </div>
              {known ? (
                <p className="text-caption-1 text-gray-600">
                  مكوّن معروف{known.allergen_codes.length ? `، يحتوي على: ${known.allergen_codes.map((code) => allergens.find((a) => a.code === code)?.name ?? code).join("، ")}` : " بدون مسببات حساسية"}.
                </p>
              ) : ingredient.name.trim() ? (
                <div className="flex flex-wrap gap-1" aria-label="مسببات الحساسية في هذا المكوّن">
                  <span className="text-caption-1 text-gray-700 me-1">مكوّن جديد، حدّد ما يحتويه:</span>
                  {allergens.map((allergen) => {
                    const isSelected = ingredient.allergen_codes.includes(allergen.code);
                    return (
                      <button key={allergen.code} type="button" aria-pressed={isSelected}
                        onClick={() => updateIngredient(index, {
                          allergen_codes: isSelected ? ingredient.allergen_codes.filter((code) => code !== allergen.code) : [...ingredient.allergen_codes, allergen.code],
                        })}
                        className={`h-7 px-2 rounded-full text-caption-1 border ${isSelected ? "bg-warning-400 border-warning-500 text-warning-600 font-bold" : "border-gray-300 text-gray-800"}`}>
                        {allergen.name}
                      </button>
                    );
                  })}
                </div>
              ) : null}
            </div>
          );
        })}
        <Button variant="outline" className="self-start" onClick={() => setIngredients((current) => [...current, { ...EMPTY_INGREDIENT }])}>
          <Icon name="fa-solid fa-plus" /> مكوّن
        </Button>
      </fieldset>

      <ErrorBanner message={error} />
      <div className="flex gap-2">
        <Button type="submit" disabled={isSaving}>{isSaving ? "جارٍ الحفظ..." : editing ? "حفظ التعديل" : "حفظ الطبق"}</Button>
        <Button variant="ghost" onClick={onCancel}>إلغاء</Button>
      </div>
    </form>
  );
}

export default function OwnerPage() {
  const [tab, setTab] = useState<OwnerTab>("menu");
  const [restaurant, setRestaurant] = useState<OwnerRestaurant | null>(null);
  const [allergens, setAllergens] = useState<Allergen[]>([]);
  const [editing, setEditing] = useState<OwnerDishDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const allergenNames = Object.fromEntries(allergens.map((allergen) => [allergen.code, allergen.name]));

  useEffect(() => {
    metaApi.allergens().then(setAllergens).catch(console.error);
    ownerApi.restaurant().then(setRestaurant).catch((loadError) => setError(loadError instanceof ApiError ? loadError.message : "تعذّر التحميل."));
  }, []);

  async function run(action: () => Promise<OwnerRestaurant>, message: string | null = null) {
    setError(null);
    setNotice(null);
    try {
      setRestaurant(await action());
      setNotice(message);
    } catch (actionError) {
      setError(actionError instanceof ApiError ? actionError.message : "تعذّر التنفيذ.");
    }
  }

  async function startEdit(dishId: string) {
    setError(null);
    try {
      setEditing(await ownerApi.dish(dishId));
      setTab("form");
    } catch (loadError) {
      setError(loadError instanceof ApiError ? loadError.message : "تعذّر تحميل الطبق.");
    }
  }

  function startNew() {
    setEditing(null);
    setTab("form");
  }

  async function handleDelete(dishId: string, dishName: string) {
    if (window.confirm(`حذف ${dishName} نهائيًا؟`)) {
      await run(() => ownerApi.deleteDish(dishId), `تم حذف ${dishName}.`);
    }
  }

  return (
    <div className="min-h-screen bg-gray-100">
      <Header />
      <main className="max-w-container mx-auto px-4 py-6 flex flex-col gap-4">
        {restaurant && (
          <header className="flex items-center gap-3">
            {restaurant.logo_url && <img src={restaurant.logo_url} alt="" className="w-12 h-12 object-contain rounded-lg bg-white" />}
            <div>
              <h1 className="text-title-2 font-bold text-gray-1000">{restaurant.name}</h1>
              <p className="text-footnote text-gray-600">{restaurant.cuisine_name} · {restaurant.dishes.length} طبق</p>
            </div>
          </header>
        )}
        <Tabs<OwnerTab>
          tabs={[
            { id: "menu", label: "قائمتي", icon: "fa-solid fa-list" },
            { id: "form", label: editing ? "تعديل طبق" : "إضافة طبق", icon: editing ? "fa-solid fa-pen" : "fa-solid fa-plus" },
            { id: "assistant", label: "مساعد المطعم", icon: "fa-solid fa-comments" },
          ]}
          active={tab}
          onChange={(next) => (next === "form" && tab !== "form" ? startNew() : setTab(next))}
        />
        <ErrorBanner message={error} />
        {notice && <p role="status" className="rounded-lg bg-positive-400 text-positive-500 text-footnote px-3 py-2">{notice}</p>}
        {!restaurant && !error && <Spinner />}

        {restaurant && tab === "menu" && (
          <div className="bg-white rounded-lg shadow-sm overflow-x-auto">
            <table className="w-full text-footnote">
              <thead className="bg-gray-100 text-gray-700">
                <tr>
                  {["الطبق", "القسم", "السعر", "مسببات الحساسية", "الحالة", ""].map((header) => (
                    <th key={header} className="text-start p-3">{header}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {restaurant.dishes.map((dish) => (
                  <tr key={dish.id} className="border-t border-gray-200">
                    <td className="p-3 font-bold">{dish.name}</td>
                    <td className="p-3 text-gray-700">{dish.category_name}</td>
                    <td className="p-3">{formatPrice(dish.price, dish.currency)}</td>
                    <td className="p-3 text-gray-700">{dish.allergen_codes.map((code) => allergenNames[code] ?? code).join("، ") || "—"}</td>
                    <td className="p-3">
                      <button type="button" onClick={() => run(() => ownerApi.setAvailability(dish.id, !dish.is_available))}
                        className={`h-8 px-3 rounded-full text-caption-1 font-bold inline-flex items-center gap-1
                          ${dish.is_available ? "bg-positive-400 text-positive-500" : "bg-gray-200 text-gray-800"}`}>
                        <Icon name={dish.is_available ? "fa-solid fa-eye" : "fa-solid fa-eye-slash"} />
                        {dish.is_available ? "متوفر" : "مخفي"}
                      </button>
                    </td>
                    <td className="p-3">
                      <div className="flex gap-1 justify-end">
                        <button type="button" onClick={() => startEdit(dish.id)}
                          className="h-8 px-3 rounded-lg text-caption-1 font-bold text-primary-400 hover:bg-primary-tint inline-flex items-center gap-1">
                          <Icon name="fa-solid fa-pen" /> تعديل
                        </button>
                        <button type="button" onClick={() => handleDelete(dish.id, dish.name)}
                          className="h-8 px-3 rounded-lg text-caption-1 font-bold text-negative-500 hover:bg-negative-400 inline-flex items-center gap-1">
                          <Icon name="fa-solid fa-trash" /> حذف
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {restaurant && tab === "form" && (
          <DishForm
            key={editing?.id ?? "new"}
            restaurant={restaurant}
            allergens={allergens}
            editing={editing}
            onSaved={(updated, message) => {
              setRestaurant(updated);
              setEditing(null);
              setNotice(message);
              setTab("menu");
            }}
            onCancel={() => {
              setEditing(null);
              setTab("menu");
            }}
          />
        )}
        {tab === "assistant" && (
          <div className="h-[70vh]">
            <ChatPanel title="مساعد المطعم" placeholder="مثلًا: ما أكثر أطباقي طلبًا؟ وما الترند الآن؟" restaurantId={null} showDishes={false} />
          </div>
        )}
      </main>
    </div>
  );
}
