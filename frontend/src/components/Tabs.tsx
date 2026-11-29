interface TabsProps<T extends string> {
  tabs: { id: T; label: string; icon: string }[];
  active: T;
  onChange: (id: T) => void;
}

export default function Tabs<T extends string>({ tabs, active, onChange }: TabsProps<T>) {
  return (
    <div role="tablist" className="flex gap-1 overflow-x-auto border-b border-gray-200">
      {tabs.map((tab) => (
        <button
          key={tab.id}
          type="button"
          role="tab"
          aria-selected={active === tab.id}
          onClick={() => onChange(tab.id)}
          className={`shrink-0 h-11 px-4 text-footnote font-bold border-b-2 -mb-px inline-flex items-center gap-2 transition-colors
            ${active === tab.id ? "border-primary-400 text-primary-400" : "border-transparent text-gray-700 hover:text-gray-1000"}`}
        >
          <i aria-hidden="true" className={tab.icon} />
          {tab.label}
        </button>
      ))}
    </div>
  );
}
