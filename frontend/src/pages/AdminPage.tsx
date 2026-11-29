import { useState } from "react";

import Header from "../components/Header";
import Tabs from "../components/Tabs";
import AgentsTab from "./admin/AgentsTab";
import ManagerTab from "./admin/ManagerTab";
import OverviewTab from "./admin/OverviewTab";
import PromptsTab from "./admin/PromptsTab";
import RestaurantsTab from "./admin/RestaurantsTab";

type AdminTab = "overview" | "agents" | "prompts" | "restaurants" | "manager";

export default function AdminPage() {
  const [tab, setTab] = useState<AdminTab>("overview");
  return (
    <div className="min-h-screen bg-gray-100">
      <Header />
      <main className="max-w-7xl mx-auto px-4 py-6 flex flex-col gap-4">
        <h1 className="text-title-2 font-bold text-gray-1000">لوحة الإدارة</h1>
        <Tabs<AdminTab>
          tabs={[
            { id: "overview", label: "الأرقام", icon: "fa-solid fa-gauge" },
            { id: "agents", label: "إعدادات الوكلاء", icon: "fa-solid fa-sliders" },
            { id: "prompts", label: "البرومبتات", icon: "fa-solid fa-file-lines" },
            { id: "restaurants", label: "المطاعم", icon: "fa-solid fa-store" },
            { id: "manager", label: "وكيل المدير", icon: "fa-solid fa-user-tie" },
          ]}
          active={tab}
          onChange={setTab}
        />
        {tab === "overview" && <OverviewTab />}
        {tab === "agents" && <AgentsTab />}
        {tab === "prompts" && <PromptsTab />}
        {tab === "restaurants" && <RestaurantsTab />}
        {tab === "manager" && <ManagerTab />}
      </main>
    </div>
  );
}
