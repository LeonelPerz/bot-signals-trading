import { Routes, Route } from "react-router-dom";
import Sidebar from "./components/layout/Sidebar";
import Dashboard from "./pages/Dashboard";
import Signals from "./pages/Signals";
import SignalDetail from "./pages/SignalDetail";
import Assets from "./pages/Assets";
import Groups from "./pages/Groups";
import PinModal from "./components/PinModal";

export default function App() {
  return (
    <div className="flex min-h-screen">
      <Sidebar />
      <main className="flex-1 ml-16 lg:ml-60">
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/signals" element={<Signals />} />
          <Route path="/signals/:id" element={<SignalDetail />} />
          <Route path="/assets" element={<Assets />} />
          <Route path="/groups" element={<Groups />} />
        </Routes>
      </main>
      <PinModal />
    </div>
  );
}
