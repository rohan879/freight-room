"use client";

import { useEffect, useState } from "react";
import { Ship, Activity, MessageSquare, AlertTriangle } from "lucide-react";

export default function Dashboard() {
  const [status, setStatus] = useState("Connecting to backend...");
  const [messages, setMessages] = useState<string[]>([]);

  useEffect(() => {
    const ws = new WebSocket(process.env.NEXT_PUBLIC_WS_URL || "ws://localhost:8000/ws");

    ws.onopen = () => {
      setStatus("Connected to Freight-Room Backend");
      ws.send("Hello from Frontend!");
    };

    ws.onmessage = (event) => {
      setMessages((prev) => [...prev, event.data]);
    };

    ws.onclose = () => {
      setStatus("Disconnected from Backend");
    };

    return () => ws.close();
  }, []);

  return (
    <main className="min-h-screen bg-slate-900 text-slate-100 p-8">
      <header className="flex justify-between items-center mb-12 border-b border-slate-700 pb-6">
        <div>
          <h1 className="text-4xl font-bold tracking-tight text-white flex items-center gap-3">
            <Ship className="h-10 w-10 text-blue-400" />
            Freight-Room
          </h1>
          <p className="text-slate-400 mt-2">Disruption War Room · Live Dashboard</p>
        </div>
        <div className="flex items-center gap-4">
          <div className={`flex items-center gap-2 px-3 py-1 rounded-full text-xs font-medium ${status.includes("Connected") ? "bg-green-500/10 text-green-400 border border-green-500/20" : "bg-yellow-500/10 text-yellow-400 border border-yellow-500/20"}`}>
            <Activity className="h-3 w-3" />
            {status}
          </div>
        </div>
      </header>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-8">
        {/* Map Panel */}
        <div className="md:col-span-2 bg-slate-800 rounded-xl border border-slate-700 h-[500px] flex items-center justify-center relative overflow-hidden">
          <div className="absolute inset-0 bg-blue-500/5 flex items-center justify-center border-2 border-dashed border-slate-700 m-4 rounded-lg">
            <p className="text-slate-500 font-mono text-sm uppercase tracking-widest">Map Component Placeholder</p>
          </div>
        </div>

        {/* Room Feed */}
        <div className="bg-slate-800 rounded-xl border border-slate-700 flex flex-col h-[500px]">
          <div className="p-4 border-b border-slate-700 flex items-center gap-2">
            <MessageSquare className="h-5 w-5 text-blue-400" />
            <h2 className="font-semibold">Band Room Feed</h2>
          </div>
          <div className="flex-1 overflow-y-auto p-4 space-y-4">
            {messages.length === 0 ? (
              <p className="text-slate-500 text-sm italic">Waiting for agent activity...</p>
            ) : (
              messages.map((msg, i) => (
                <div key={i} className="bg-slate-700/50 p-3 rounded-lg border border-slate-600 text-sm font-mono">
                  {msg}
                </div>
              ))
            )}
          </div>
        </div>

        {/* Options Table */}
        <div className="md:col-span-2 bg-slate-800 rounded-xl border border-slate-700 p-6">
          <div className="flex items-center justify-between mb-6">
            <h2 className="text-xl font-semibold flex items-center gap-2">
              <AlertTriangle className="h-5 w-5 text-yellow-500" />
              Recovery Options
            </h2>
            <div className="text-xs text-slate-500">Real D&D Tariffs Applied</div>
          </div>
          <div className="border-t border-slate-700 pt-4">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="text-slate-400 uppercase text-[10px] tracking-wider">
                  <th className="pb-3">Option</th>
                  <th className="pb-3">Feasibility</th>
                  <th className="pb-3 text-right">ETA Delta</th>
                  <th className="pb-3 text-right">Cost Impact</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-700">
                <tr className="text-slate-500">
                  <td className="py-4 italic" colSpan={4}>No active disruptions detected</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        {/* Stats / Controls */}
        <div className="bg-slate-800 rounded-xl border border-slate-700 p-6">
          <h2 className="font-semibold mb-4">Task State</h2>
          <div className="space-y-3">
             {[
               { name: "Detection", status: "Active" },
               { name: "Negotiation", status: "Idle" },
               { name: "Approval", status: "Idle" }
             ].map((t) => (
               <div key={t.name} className="flex justify-between items-center text-sm">
                 <span className="text-slate-400">{t.name}</span>
                 <span className={`px-2 py-0.5 rounded text-[10px] uppercase font-bold ${t.status === 'Active' ? 'bg-blue-500/20 text-blue-400' : 'bg-slate-700 text-slate-500'}`}>{t.status}</span>
               </div>
             ))}
          </div>
        </div>
      </div>
    </main>
  );
}
