import { useState } from "react";
import Admin from "./Admin.jsx";
import Catalog from "./Catalog.jsx";

const TABS = [
  { id: "catalog", label: "Cardápio & Pedido" },
  { id: "admin", label: "Painel Cozinha / Admin" },
];

export default function App() {
  const [tab, setTab] = useState("catalog");

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <p className="eyebrow">Cantina Express</p>
          <h1>Pedidos rápidos</h1>
        </div>
        <nav className="tabs" aria-label="Seções">
          {TABS.map((item) => (
            <button
              key={item.id}
              type="button"
              className={tab === item.id ? "tab active" : "tab"}
              aria-pressed={tab === item.id}
              onClick={() => setTab(item.id)}
            >
              {item.label}
            </button>
          ))}
        </nav>
      </header>
      <main>{tab === "catalog" ? <Catalog /> : <Admin />}</main>
    </div>
  );
}
