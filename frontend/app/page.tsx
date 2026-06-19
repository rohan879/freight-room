"use client";

import { useEffect, useState, useRef } from "react";
import { 
  Ship, 
  Activity, 
  MessageSquare, 
  AlertTriangle, 
  ShieldCheck, 
  UserCheck, 
  ShieldAlert, 
  Clock, 
  DollarSign, 
  ExternalLink, 
  CheckCircle2, 
  XCircle, 
  ArrowRight, 
  Layers, 
  RefreshCw,
  Info
} from "lucide-react";
import maplibregl from "maplibre-gl";

interface Incident {
  id: number;
  band_room_id: string;
  phase: string;
}

interface DisruptionEvent {
  vessel: string;
  mmsi: number;
  port: string;
  type: string;
  severity: string;
  detected_at: string;
}

interface AffectedParty {
  importer_name: string;
  cargo_desc: string;
  bol_ref: string;
  inferred: boolean;
  basis: string;
  source_url: string;
}

interface RecoveryOption {
  id: number;
  proposer: string;
  type: string;
  feasibility: string;
  eta_delta_hours: number;
  cost_delta: number | null;
  risk: string;
  rationale: string;
  source_url: string;
}

interface Participant {
  role: string;
  framework: string;
  status: string;
}

interface Recommendation {
  option_id: number;
  type: string;
  proposer: string;
  feasibility: string;
  eta_delta_hours: number;
  cost_delta: number | null;
  rationale: string;
  vote_score?: number;
  contested: boolean;
}

interface Dissent {
  objection: string;
  material: boolean;
  target_option_id: number;
}

interface IncidentSnapshot {
  incident: Incident | null;
  event: DisruptionEvent | null;
  affected_parties: AffectedParty[];
  options: RecoveryOption[];
  participants: Participant[];
  recommendation: Recommendation | null;
  dissent: Dissent | null;
}

// Room Event schema from contract B
interface RoomEvent {
  kind: "room_created" | "agent_recruited" | "message" | "option_added" | "phase_change" | "decision";
  room_id: string;
  ts: string;
  payload: any;
}

export default function Dashboard() {
  const [snapshot, setSnapshot] = useState<IncidentSnapshot>({
    incident: null,
    event: null,
    affected_parties: [],
    options: [],
    participants: [],
    recommendation: null,
    dissent: null,
  });
  
  const [status, setStatus] = useState("Connecting to backend...");
  const [wsEvents, setWsEvents] = useState<RoomEvent[]>([]);
  const [dollarAccumulator, setDollarAccumulator] = useState(0);
  const [decisionReason, setDecisionReason] = useState("");
  const [submittingDecision, setSubmittingDecision] = useState(false);
  const [selectedDecisionOption, setSelectedDecisionOption] = useState<number | null>(null);

  // References
  const mapContainerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const vesselMarkersRef = useRef<{ [mmsi: number]: maplibregl.Marker }>({});
  const polygonSourceAddedRef = useRef<boolean>(false);
  
  const apiBaseUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
  const wsUrl = process.env.NEXT_PUBLIC_WS_URL || "ws://localhost:8000/ws";

  // 1. Initial REST fetch for active incident and vessel positions
  const fetchActiveIncident = async () => {
    try {
      const res = await fetch(`${apiBaseUrl}/incidents/active`);
      const data = await res.json();
      if (data && data.incident) {
        setSnapshot(data);
        if (data.recommendation) {
          setSelectedDecisionOption(data.recommendation.option_id);
        }
      } else {
        setSnapshot({
          incident: null,
          event: null,
          affected_parties: [],
          options: [],
          participants: [],
          recommendation: null,
          dissent: null,
        });
      }
    } catch (err) {
      console.error("Failed to fetch active incident snapshot:", err);
    }
  };

  // 2. Load vessels & draw anchorages on the map
  const updateMapLayers = async () => {
    if (!mapRef.current) return;

    try {
      const res = await fetch(`${apiBaseUrl}/vessels/positions`);
      const data = await res.json();
      
      const { vessels, anchorages } = data;
      
      // Update Vessel Markers
      vessels.forEach((v: any) => {
        const isDisrupted = snapshot.event && snapshot.event.mmsi === v.mmsi;
        
        // Remove existing marker if exists to avoid duplication
        if (vesselMarkersRef.current[v.mmsi]) {
          vesselMarkersRef.current[v.mmsi].remove();
        }
        
        // Create styled marker element
        const el = document.createElement("div");
        el.className = isDisrupted 
          ? "w-8 h-8 rounded-full border-2 border-red-500 bg-red-600/30 flex items-center justify-center cursor-pointer vessel-pulse-marker"
          : "w-5 h-5 rounded-full border border-blue-400 bg-slate-800/80 flex items-center justify-center cursor-pointer hover:bg-blue-500 transition-colors";
        
        // Insert mini ship icon
        el.innerHTML = `<svg xmlns="http://www.w3.org/2000/svg" width="${isDisrupted ? 16 : 10}" height="${isDisrupted ? 16 : 10}" viewBox="0 0 24 24" fill="none" stroke="${isDisrupted ? '#ef4444' : '#60a5fa'}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M2 21h20"/><path d="M19.3 14.8C21.1 13.5 22 11.7 22 10c0-3.9-3.1-7-7-7-2 0-3.8.8-5.2 2.2L3 12v6h6l6.8-6.8c1.4-1.4 3.2-2.2 5.2-2.2z"/></svg>`;
        
        // Configure Popup details
        const popup = new maplibregl.Popup({ offset: 15 }).setHTML(`
          <div className="text-xs font-sans space-y-1">
            <div className="font-bold text-slate-100 flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full ${isDisrupted ? 'bg-red-500' : 'bg-green-500'}"></span>
              ${v.name}
            </div>
            <div className="text-slate-400">MMSI: ${v.mmsi}</div>
            <div className="text-slate-400">Destination: ${v.destination || 'N/A'}</div>
            <div className="text-slate-400">SOG: ${v.sog} kn | COG: ${v.cog}°</div>
            ${isDisrupted ? '<div className="text-red-400 font-bold mt-1">⚠️ INCIDENT VESSEL</div>' : ''}
          </div>
        `);

        const marker = new maplibregl.Marker(el)
          .setLngLat([v.lon, v.lat])
          .setPopup(popup)
          .addTo(mapRef.current!);
          
        vesselMarkersRef.current[v.mmsi] = marker;

        // Fly-to disrupted vessel on load
        if (isDisrupted && mapRef.current) {
          mapRef.current.flyTo({
            center: [v.lon, v.lat],
            zoom: 12,
            speed: 1.2,
            curve: 1.4,
            essential: true
          });
        }
      });

      // Draw Anchorage Polygons
      const map = mapRef.current;
      if (anchorages && anchorages.length > 0) {
        anchorages.forEach((anchorage: any) => {
          const sourceId = `anchorage-src-${anchorage.port_code}`;
          const layerId = `anchorage-layer-${anchorage.port_code}`;
          
          if (map.getSource(sourceId)) {
            // Update source data
            const src = map.getSource(sourceId) as maplibregl.GeoJSONSource;
            src.setData({
              type: "Feature",
              geometry: {
                type: "Polygon",
                // Convert ports.py [lat, lon] to geojson [lon, lat]
                coordinates: [[...anchorage.polygon.map((p: any) => [p[1], p[0]]), [anchorage.polygon[0][1], anchorage.polygon[0][0]]]]
              },
              properties: {}
            });
          } else {
            // Add source and layer
            map.addSource(sourceId, {
              type: "geojson",
              data: {
                type: "Feature",
                geometry: {
                  type: "Polygon",
                  coordinates: [[...anchorage.polygon.map((p: any) => [p[1], p[0]]), [anchorage.polygon[0][1], anchorage.polygon[0][0]]]]
                },
                properties: {}
              }
            });

            map.addLayer({
              id: layerId,
              type: "fill",
              source: sourceId,
              layout: {},
              paint: {
                "fill-color": "#eab308",
                "fill-opacity": 0.12,
                "fill-outline-color": "#eab308"
              }
            });

            // Add border layer
            map.addLayer({
              id: `${layerId}-border`,
              type: "line",
              source: sourceId,
              layout: {},
              paint: {
                "line-color": "#eab308",
                "line-width": 1.5,
                "line-dasharray": [3, 2]
              }
            });
          }
        });
      }

    } catch (err) {
      console.error("Failed to load map data layers:", err);
    }
  };

  // 3. Demurrage Dollar-Meter Tick
  useEffect(() => {
    // Maersk/NYK demurrage: Reefer is $350/day ($14.58/hr = $0.00405/sec), Dry is $150/day ($6.25/hr = $0.00173/sec)
    // Assume incident dwell baseline: let's compute based on number of containers or a constant $1,200/day ($50/hr = $0.01388/sec)
    // Start dollar accumulator from a base: e.g. duration of incident in seconds * rate
    if (!snapshot.event) {
      setDollarAccumulator(0);
      return;
    }

    const detectedTime = new Date(snapshot.event.detected_at).getTime();
    const nowTime = new Date().getTime();
    const elapsedSeconds = Math.max(0, (nowTime - detectedTime) / 1000);
    
    // Compute total rate: let's count dry vs reefer in cargo
    let ratePerSecond = 0.01388; // Default $1200/day
    const reeferCount = snapshot.affected_parties.filter(p => p.cargo_desc.toLowerCase().includes("reefer") || p.cargo_desc.toLowerCase().includes("temp")).length;
    const dryCount = Math.max(1, snapshot.affected_parties.length - reeferCount);
    
    const totalDailyRate = (reeferCount * 350) + (dryCount * 150);
    ratePerSecond = totalDailyRate / 86400;

    // Set initial accumulated value
    setDollarAccumulator(elapsedSeconds * ratePerSecond);

    // Set up timer for live increments
    const interval = setInterval(() => {
      setDollarAccumulator((prev) => prev + ratePerSecond * 0.1);
    }, 100);

    return () => clearInterval(interval);
  }, [snapshot.event, snapshot.affected_parties]);

  // 4. Initialize MapLibre Map
  useEffect(() => {
    if (!mapContainerRef.current) return;
    
    // Centered on the Los Angeles / Long Beach port complex (the demo port);
    // the map flies to the disrupted vessel once an incident is active.
    const map = new maplibregl.Map({
      container: mapContainerRef.current,
      style: "https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json",
      center: [-118.21, 33.74],
      zoom: 10,
      pitch: 45,
      bearing: 15
    });

    mapRef.current = map;

    map.on("load", () => {
      updateMapLayers();
    });

    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, []);

  // Update map layer on new incidents
  useEffect(() => {
    if (snapshot.event && mapRef.current) {
      updateMapLayers();
    }
  }, [snapshot.event]);

  // 5. Establish WebSocket Connection
  useEffect(() => {
    fetchActiveIncident();
    
    let socket: WebSocket;
    let reconnectTimeout: any;

    const connectWS = () => {
      socket = new WebSocket(wsUrl);

      socket.onopen = () => {
        setStatus("Live Connected");
        fetchActiveIncident(); // Refresh on connect
      };

      socket.onmessage = (event) => {
        try {
          const parsed: RoomEvent = JSON.parse(event.data);
          console.log("WebSocket event received:", parsed);

          // Add to local feed
          setWsEvents((prev) => [parsed, ...prev]);

          // Dynamically patch snapshot on critical transitions
          if (parsed.kind === "phase_change") {
            setSnapshot((prev) => {
              if (!prev.incident) return prev;
              return {
                ...prev,
                incident: {
                  ...prev.incident,
                  phase: parsed.payload.phase
                }
              };
            });
            fetchActiveIncident(); // Full resync to load updated options/recommendations
          } else if (parsed.kind === "option_added") {
            fetchActiveIncident(); // Trigger load of new options
          } else if (parsed.kind === "decision") {
            fetchActiveIncident(); // Fetch decisions
          } else if (parsed.kind === "room_created") {
            fetchActiveIncident(); // Seeding new room
          }
        } catch (err) {
          // Fallback if websocket receives a plain text string instead of json schema
          console.warn("WS received non-JSON message:", event.data);
          const rawEvent: RoomEvent = {
            kind: "message",
            room_id: snapshot.incident?.band_room_id || "",
            ts: new Date().toISOString(),
            payload: { sender: "System", text: event.data }
          };
          setWsEvents((prev) => [rawEvent, ...prev]);
        }
      };

      socket.onclose = () => {
        setStatus("Disconnected. Reconnecting...");
        reconnectTimeout = setTimeout(connectWS, 3000);
      };

      socket.onerror = (err) => {
        console.error("WS connection error:", err);
      };
    };

    connectWS();

    return () => {
      if (socket) socket.close();
      clearTimeout(reconnectTimeout);
    };
  }, []);

  // 6. Ops Manager human approval handler
  const handleDecision = async (action: "approve" | "reject") => {
    if (!snapshot.incident) return;
    
    setSubmittingDecision(true);
    try {
      const payload = {
        action,
        actor: "Ops Manager",
        reason: decisionReason,
        option_id: selectedDecisionOption
      };
      
      const res = await fetch(`${apiBaseUrl}/incidents/${snapshot.incident.id}/decision`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json"
        },
        body: JSON.stringify(payload)
      });
      
      if (res.ok) {
        const data = await res.json();
        setSnapshot(data);
        setDecisionReason("");
      } else {
        alert("Failed to submit decision: " + res.statusText);
      }
    } catch (err) {
      console.error("Error submitting decision:", err);
      alert("Network error submitting decision");
    } finally {
      setSubmittingDecision(false);
    }
  };

  // Helper to format event timestamps
  const formatTime = (isoString: string) => {
    try {
      const d = new Date(isoString);
      return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
    } catch (e) {
      return "";
    }
  };

  // Phase tracker display items
  const phases = [
    { key: "detected", name: "Detection" },
    { key: "negotiating", name: "Negotiation" },
    { key: "options_collected", name: "Collected" },
    { key: "evaluating", name: "Evaluating" },
    { key: "awaiting_approval", name: "Approval Gate" },
    { key: "approved", name: "Approved" },
    { key: "rejected", name: "Rejected" }
  ];

  // Helper to get active step index
  const activePhase = snapshot.incident?.phase || "detected";
  const activeIndex = phases.findIndex(p => p.key === activePhase);

  // Render handoff arrow message formatter
  const renderMessageText = (text: string) => {
    // Parse @mentions and replace with colored spans
    const parts = text.split(/(@\w+|@\[\[.*?\]\])/g);
    return parts.map((part, index) => {
      if (part.startsWith("@")) {
        return (
          <span key={index} className="text-blue-400 font-bold px-1 py-0.5 rounded bg-blue-950/40 border border-blue-800/30">
            {part}
          </span>
        );
      }
      return part;
    });
  };

  return (
    <main className="min-h-screen bg-slate-950 text-slate-100 p-6 flex flex-col gap-6">
      {/* Top Banner */}
      <header className="flex flex-col md:flex-row justify-between items-start md:items-center gap-4 border-b border-slate-800 pb-4">
        <div>
          <div className="flex items-center gap-3">
            <div className="p-2.5 bg-blue-600/10 border border-blue-500/20 rounded-xl text-blue-400">
              <Ship className="h-7 w-7" />
            </div>
            <div>
              <h1 className="text-2xl font-bold tracking-tight text-white flex items-center gap-2.5">
                Freight-Room War Room
              </h1>
              <p className="text-xs text-slate-400">Supply Chain Disruption & Response Orchestrator</p>
            </div>
          </div>
        </div>
        
        <div className="flex items-center gap-3 self-stretch md:self-auto justify-between">
          {/* Status indicators */}
          <div className="flex items-center gap-3">
            <button 
              onClick={fetchActiveIncident} 
              className="p-2 bg-slate-900 border border-slate-800 rounded-lg text-slate-400 hover:text-white transition-colors"
              title="Refresh Data"
            >
              <RefreshCw className="h-4 w-4" />
            </button>
            <div className={`flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs font-semibold ${status.includes("Live") ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/20" : "bg-amber-500/10 text-amber-400 border border-amber-500/20"}`}>
              <Activity className="h-3.5 w-3.5 animate-pulse" />
              {status}
            </div>
          </div>
        </div>
      </header>

      {/* Main Grid */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6 flex-1">
        {/* Left Side: Map & Options */}
        <div className="xl:col-span-2 flex flex-col gap-6">
          
          {/* Active Phase Pipeline Bar */}
          <div className="bg-slate-900 border border-slate-850 rounded-xl p-4 flex flex-col gap-3">
            <div className="flex items-center gap-1.5 text-xs text-slate-400 font-bold uppercase tracking-wider">
              <Layers className="h-3.5 w-3.5 text-blue-400" />
              Pipeline Progress
            </div>
            
            <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-850 pt-3">
              {phases.map((p, idx) => {
                const isCompleted = idx < activeIndex || activePhase === "approved" || activePhase === "rejected";
                const isActive = idx === activeIndex && activePhase !== "approved" && activePhase !== "rejected";
                const isSpecial = p.key === "approved" || p.key === "rejected";
                
                // Don't show inactive resolved status in the line
                if (isSpecial && activePhase !== p.key) return null;
                
                return (
                  <div key={p.key} className="flex items-center gap-2 flex-1 min-w-[90px]">
                    <div className="flex items-center gap-1.5">
                      <div className={`w-6 h-6 rounded-full flex items-center justify-center text-[10px] font-bold border transition-colors ${
                        isCompleted 
                          ? "bg-emerald-500/20 text-emerald-400 border-emerald-500" 
                          : isActive 
                            ? "bg-blue-600 text-white border-blue-500 animate-pulse" 
                            : "bg-slate-950 text-slate-500 border-slate-800"
                      }`}>
                        {isCompleted ? "✓" : idx + 1}
                      </div>
                      <span className={`text-xs font-semibold ${isActive ? "text-white font-bold" : isCompleted ? "text-slate-300" : "text-slate-500"}`}>
                        {p.name}
                      </span>
                    </div>
                    {idx < 4 && <ArrowRight className="h-3 w-3 text-slate-700 hidden sm:block ml-auto" />}
                  </div>
                );
              })}
            </div>
          </div>

          {/* Map & Dollar Meter */}
          <div className="bg-slate-900 border border-slate-850 rounded-xl overflow-hidden h-[450px] relative flex flex-col">
            <div className="absolute top-4 left-4 z-10 bg-slate-950/80 backdrop-blur border border-slate-850 p-3 rounded-lg flex items-center gap-4 shadow-xl">
              <div>
                <div className="text-[10px] text-slate-400 font-bold uppercase tracking-wider">Incident Target</div>
                <div className="text-sm font-bold text-white flex items-center gap-1.5">
                  <span className="w-2.5 h-2.5 rounded-full bg-red-500 animate-ping"></span>
                  {snapshot.event ? snapshot.event.vessel : "No Active Incident"}
                </div>
              </div>
              
              {snapshot.event && (
                <div className="border-l border-slate-800 pl-4 flex items-center gap-2.5">
                  <div>
                    <div className="text-[10px] text-slate-400 font-bold uppercase tracking-wider flex items-center gap-1">
                      <DollarSign className="h-3 w-3 text-red-500" />
                      D&D Cost of Inaction
                    </div>
                    <div className="text-xl font-bold font-mono text-red-400 tracking-wider">
                      ${dollarAccumulator.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                    </div>
                  </div>
                </div>
              )}
            </div>

            <div ref={mapContainerRef} className="flex-1 w-full h-full" />
            
            {/* Map Provenance footer */}
            <div className="bg-slate-950/90 border-t border-slate-850 px-4 py-2 flex items-center justify-between text-[10px] text-slate-500">
              <div className="flex items-center gap-2">
                <span className="px-1.5 py-0.5 rounded bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 font-mono">Live AIS</span>
                <span>Vessel reporting active via satellite stream</span>
              </div>
              <div>Source: MapLibre GL / CartoDB</div>
            </div>
          </div>

          {/* Options Table */}
          <div className="bg-slate-900 border border-slate-850 rounded-xl p-5 flex flex-col gap-4">
            <div className="flex items-center justify-between">
              <h2 className="text-md font-bold text-white flex items-center gap-2">
                <AlertTriangle className="h-5 w-5 text-amber-500" />
                Comparison Matrix (Demurrage Grounded)
              </h2>
              <span className="px-2 py-0.5 rounded bg-blue-500/10 text-blue-400 border border-blue-500/20 text-[10px] font-bold uppercase tracking-wider">
                Tariff Provenance
              </span>
            </div>
            
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="text-slate-400 border-b border-slate-800 uppercase text-[10px] tracking-wider">
                    <th className="pb-3 font-semibold">Proposer</th>
                    <th className="pb-3 font-semibold">Strategy</th>
                    <th className="pb-3 font-semibold">Feasibility</th>
                    <th className="pb-3 font-semibold text-right">ETA Delta</th>
                    <th className="pb-3 font-semibold text-right">Cost Delta</th>
                    <th className="pb-3 font-semibold max-w-[200px]">Tariff Rationale</th>
                    <th className="pb-3 font-semibold text-right">Source</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-850 font-sans">
                  {snapshot.options.length === 0 ? (
                    <tr>
                      <td className="py-6 text-slate-500 italic text-center" colSpan={7}>
                        Waiting for agents to propose tariff-grounded recovery options...
                      </td>
                    </tr>
                  ) : (
                    snapshot.options.map((opt) => (
                      <tr key={opt.id} className="hover:bg-slate-950/40 transition-colors">
                        <td className="py-3.5 flex items-center gap-1.5">
                          <span className={`w-2 h-2 rounded-full ${opt.proposer === 'logistics' ? 'bg-blue-400' : 'bg-amber-400'}`}></span>
                          <span className="font-bold text-slate-200 capitalize">{opt.proposer}</span>
                        </td>
                        <td className="py-3.5">
                          <span className="px-2 py-0.5 rounded-md text-[10px] font-bold uppercase border border-slate-800 bg-slate-950 text-slate-300">
                            {opt.type}
                          </span>
                        </td>
                        <td className="py-3.5">
                          <span className={`font-semibold ${
                            opt.feasibility.toLowerCase() === 'high' ? 'text-emerald-400' :
                            opt.feasibility.toLowerCase() === 'medium' ? 'text-amber-400' : 'text-rose-400'
                          }`}>
                            {opt.feasibility}
                          </span>
                        </td>
                        <td className="py-3.5 text-right font-mono text-slate-300">
                          {opt.eta_delta_hours > 0 ? `+${opt.eta_delta_hours}` : opt.eta_delta_hours} hrs
                        </td>
                        <td className="py-3.5 text-right font-mono font-bold text-slate-200">
                          {opt.cost_delta !== null 
                            ? `$${opt.cost_delta.toLocaleString('en-US', { minimumFractionDigits: 2 })}` 
                            : <span className="text-slate-600 italic">None (TBD)</span>}
                        </td>
                        <td className="py-3.5 max-w-[200px] text-slate-400 truncate" title={opt.rationale || ""}>
                          {opt.rationale || "N/A"}
                        </td>
                        <td className="py-3.5 text-right">
                          {opt.source_url ? (
                            <a
                              href={opt.source_url}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="inline-flex items-center gap-1 text-blue-400 hover:text-blue-300 transition-colors hover:underline"
                            >
                              <span className="px-1.5 py-0.5 rounded bg-blue-500/10 border border-blue-500/20 font-bold text-[9px] uppercase">
                                Tariff Page
                              </span>
                              <ExternalLink className="h-3 w-3" />
                            </a>
                          ) : (
                            <span className="text-slate-600 text-[9px] italic">no cited tariff</span>
                          )}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>

        {/* Right Side: Agent feed & Human Gate */}
        <div className="flex flex-col gap-6">
          
          {/* Human gate Approval panel */}
          {snapshot.incident && activePhase === "awaiting_approval" && (
            <div className="bg-slate-900 border-2 border-blue-500/80 shadow-lg shadow-blue-500/10 rounded-xl p-5 flex flex-col gap-4 animate-pulse-once">
              <div className="flex items-center gap-2 border-b border-slate-800 pb-3">
                <ShieldCheck className="h-6 w-6 text-blue-400" />
                <div>
                  <h2 className="text-md font-bold text-white">Ops Manager Approval Gate</h2>
                  <p className="text-[10px] text-slate-400">Review recommendations and authorize recovery</p>
                </div>
              </div>

              {snapshot.recommendation && (
                <div className="bg-blue-950/20 border border-blue-900/40 p-4 rounded-lg flex flex-col gap-2.5">
                  <div className="flex items-center justify-between">
                    <span className="text-[10px] uppercase font-bold text-blue-400 tracking-wider flex items-center gap-1.5">
                      Top Recommendation
                      {typeof snapshot.recommendation.vote_score === "number" && (
                        <span className="px-1.5 py-0.5 rounded bg-blue-500/10 text-blue-300 border border-blue-500/20 text-[9px] font-bold normal-case tracking-normal">
                          quorum vote: {snapshot.recommendation.vote_score.toFixed(2)}
                        </span>
                      )}
                    </span>
                    {snapshot.recommendation.contested && (
                      <span className="flex items-center gap-1 px-2 py-0.5 rounded bg-rose-500/15 text-rose-400 border border-rose-500/25 text-[9px] font-bold">
                        <ShieldAlert className="h-3 w-3" />
                        CONTESTED BY DISSENT
                      </span>
                    )}
                  </div>
                  
                  <div className="flex justify-between items-center">
                    <div className="text-lg font-bold text-white flex items-center gap-2">
                      <span className="px-2.5 py-0.5 rounded bg-blue-500 text-white font-bold text-xs uppercase">
                        {snapshot.recommendation.type}
                      </span>
                      by {snapshot.recommendation.proposer}
                    </div>
                    <div className="text-right">
                      <div className="text-[9px] text-slate-400">ETA DELTA</div>
                      <div className="text-sm font-bold text-slate-200">+{snapshot.recommendation.eta_delta_hours} hrs</div>
                    </div>
                  </div>

                  <p className="text-xs text-slate-300 italic border-l-2 border-blue-800 pl-3">
                    &quot;{snapshot.recommendation.rationale}&quot;
                  </p>
                </div>
              )}

              {/* Recorded Dissent if any */}
              {snapshot.dissent && (
                <div className="bg-rose-950/15 border border-rose-900/35 p-4 rounded-lg flex flex-col gap-2.5">
                  <div className="text-[10px] uppercase font-bold text-rose-400 tracking-wider flex items-center gap-1.5">
                    <ShieldAlert className="h-3.5 w-3.5" />
                    Recorded Adversarial Dissent (Dissent-Agent)
                  </div>
                  <p className="text-xs text-slate-300">
                    {snapshot.dissent.objection}
                  </p>
                  <div className="flex items-center gap-2 text-[10px] text-slate-400">
                    <span className="px-1 bg-rose-500/10 text-rose-400 border border-rose-500/20 font-bold rounded">
                      Material: {snapshot.dissent.material ? "YES" : "NO"}
                    </span>
                  </div>
                </div>
              )}

              {/* Action Form */}
              <div className="flex flex-col gap-3">
                <label className="text-xs font-semibold text-slate-400">Decision Rationale / Comments</label>
                <textarea 
                  value={decisionReason}
                  onChange={(e) => setDecisionReason(e.target.value)}
                  placeholder="State your operational justification for authorization/rejection..."
                  className="bg-slate-950 border border-slate-800 p-3 rounded-lg text-xs h-20 text-slate-100 placeholder-slate-600 focus:outline-none focus:border-blue-500 resize-none font-sans"
                />
              </div>

              <div className="grid grid-cols-2 gap-3 pt-2">
                <button
                  onClick={() => handleDecision("approve")}
                  disabled={submittingDecision || !decisionReason}
                  className="py-2.5 rounded-lg text-xs font-bold bg-emerald-600 hover:bg-emerald-500 disabled:bg-slate-800 disabled:text-slate-600 border border-emerald-500/20 disabled:border-slate-800 text-white flex items-center justify-center gap-1.5 transition-colors"
                >
                  <CheckCircle2 className="h-4 w-4" />
                  Approve Plan
                </button>
                <button
                  onClick={() => handleDecision("reject")}
                  disabled={submittingDecision || !decisionReason}
                  className="py-2.5 rounded-lg text-xs font-bold bg-rose-600 hover:bg-rose-500 disabled:bg-slate-800 disabled:text-slate-600 border border-rose-500/20 disabled:border-slate-800 text-white flex items-center justify-center gap-1.5 transition-colors"
                >
                  <XCircle className="h-4 w-4" />
                  Reject & Escalate
                </button>
              </div>
            </div>
          )}

          {/* Locked Decisions Panel */}
          {snapshot.incident && (activePhase === "approved" || activePhase === "rejected") && (
            <div className={`bg-slate-900 border rounded-xl p-5 flex flex-col gap-3.5 shadow-lg ${
              activePhase === "approved" 
                ? "border-emerald-500/60 shadow-emerald-500/5" 
                : "border-rose-500/60 shadow-rose-500/5"
            }`}>
              <div className="flex items-center gap-2 border-b border-slate-800 pb-3">
                {activePhase === "approved" 
                  ? <CheckCircle2 className="h-6 w-6 text-emerald-400" />
                  : <XCircle className="h-6 w-6 text-rose-400" />}
                <div>
                  <h2 className="text-md font-bold text-white capitalize">Plan {activePhase}</h2>
                  <p className="text-[10px] text-slate-400">Operational Gate Locked & Executed</p>
                </div>
              </div>
              <div className="text-xs text-slate-300 bg-slate-950 p-4 border border-slate-850 rounded-lg">
                <div className="font-bold text-slate-400 mb-1">Human Decision Log:</div>
                <div className="italic text-slate-200">&quot;Authorization submitted by Ops Manager. Phase advanced.&quot;</div>
              </div>
              {snapshot.incident && (
                <a
                  href={`${apiBaseUrl}/incidents/${snapshot.incident.id}/dossier`}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="mt-1 inline-flex items-center justify-center gap-2 py-2.5 rounded-lg text-xs font-bold bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-100 transition-colors"
                >
                  <ExternalLink className="h-4 w-4" />
                  Download Audit Dossier (one-page decision record)
                </a>
              )}
            </div>
          )}

          {/* Band Room Structured Feed */}
          <div className="bg-slate-900 border border-slate-850 rounded-xl flex flex-col h-[520px]">
            <div className="p-4 border-b border-slate-850 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <MessageSquare className="h-5 w-5 text-blue-400" />
                <h2 className="font-bold text-sm text-white">Band Room Feed (Structured)</h2>
              </div>
              <span className="text-[9px] font-bold text-slate-400 px-2 py-0.5 bg-slate-950 border border-slate-850 rounded-md">
                Contract B Shape
              </span>
            </div>
            
            <div className="flex-1 overflow-y-auto p-4 space-y-4 custom-scrollbar">
              {wsEvents.length === 0 ? (
                <div className="h-full flex flex-col items-center justify-center text-slate-500 gap-2">
                  <Info className="h-8 w-8 text-slate-700 animate-pulse" />
                  <p className="text-xs italic text-center">Waiting for Redis &apos;room_events&apos; publishes...</p>
                </div>
              ) : (
                wsEvents.map((evt, i) => {
                  const timestampStr = formatTime(evt.ts);
                  
                  // Custom rendering per EVENT KIND
                  switch (evt.kind) {
                    case "room_created":
                      return (
                        <div key={i} className="bg-blue-950/15 border border-blue-900/30 p-3.5 rounded-lg flex flex-col gap-1.5 shadow-md">
                          <div className="flex justify-between items-center text-[10px] text-blue-400 font-bold uppercase tracking-wider">
                            <span>Room Opened</span>
                            <span>{timestampStr}</span>
                          </div>
                          <div className="text-xs font-bold text-white">
                            Incident Room created for Vessel: <span className="text-blue-300">{evt.payload.vessel}</span> @ Port: {evt.payload.port}
                          </div>
                          <div className="text-[10px] text-slate-400">Incident ID: #{evt.payload.incident_id}</div>
                        </div>
                      );

                    case "agent_recruited":
                      return (
                        <div key={i} className="bg-slate-950/70 border border-slate-850 p-3 rounded-lg flex items-center justify-between shadow-sm">
                          <div className="flex items-center gap-2.5">
                            <div className="w-8 h-8 rounded-lg bg-slate-800 border border-slate-750 flex items-center justify-center text-xs font-bold text-blue-400 uppercase">
                              {evt.payload.role.slice(0, 2)}
                            </div>
                            <div>
                              <div className="text-xs font-bold text-slate-200 capitalize">{evt.payload.role} Joining</div>
                              <div className="text-[9px] text-slate-500">Framework: {evt.payload.framework || "Agent"}</div>
                            </div>
                          </div>
                          <span className="px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 text-[9px] font-bold uppercase">
                            Joined
                          </span>
                        </div>
                      );

                    case "option_added":
                      return (
                        <div key={i} className="bg-slate-900 border-l-4 border-amber-500 bg-amber-950/5 p-3.5 rounded-r-lg flex flex-col gap-1.5 shadow-sm border border-slate-850">
                          <div className="flex justify-between items-center text-[10px] text-amber-400 font-bold uppercase tracking-wider">
                            <span>Option Proposed</span>
                            <span>{timestampStr}</span>
                          </div>
                          <div className="text-xs font-bold text-white flex justify-between items-center">
                            <span>Option: <span className="uppercase text-amber-300 font-extrabold">{evt.payload.type}</span></span>
                            <span className="font-mono text-amber-400">
                              {evt.payload.cost_delta !== null ? `$${evt.payload.cost_delta.toLocaleString()}` : "$0.00"}
                            </span>
                          </div>
                          <div className="text-[10px] text-slate-400">
                            By {evt.payload.proposer} (ETA Change: {evt.payload.eta_delta_hours} hrs)
                          </div>
                        </div>
                      );

                    case "phase_change":
                      return (
                        <div key={i} className="flex justify-center my-1">
                          <div className="px-3 py-1 rounded-full bg-slate-950 border border-slate-850 text-slate-400 text-[10px] font-bold tracking-wider uppercase flex items-center gap-1.5">
                            <Clock className="h-3 w-3 text-blue-400" />
                            Phase Shift: <span className="text-white font-extrabold">{evt.payload.phase}</span>
                          </div>
                        </div>
                      );

                    case "decision":
                      const isApp = evt.payload.action.toLowerCase() === "approve";
                      return (
                        <div key={i} className={`border p-4 rounded-lg flex flex-col gap-2 shadow-md ${
                          isApp ? "bg-emerald-950/10 border-emerald-900/40" : "bg-rose-950/10 border-rose-900/40"
                        }`}>
                          <div className="flex justify-between items-center text-[10px] font-bold uppercase tracking-wider">
                            <span className={isApp ? "text-emerald-400" : "text-rose-400"}>
                              Human Gate Authorization: {evt.payload.action}d
                            </span>
                            <span className="text-slate-500">{timestampStr}</span>
                          </div>
                          <div className="text-xs text-white">
                            <span className="font-bold text-slate-300">{evt.payload.actor}</span>: &quot;{evt.payload.reason}&quot;
                          </div>
                          {evt.payload.option_id && (
                            <div className="text-[10px] text-slate-400">Target Option ID: #{evt.payload.option_id}</div>
                          )}
                        </div>
                      );

                    case "message":
                    default:
                      const sender = evt.payload.sender || "Agent";
                      return (
                        <div key={i} className="bg-slate-950/40 border border-slate-850 p-3.5 rounded-lg flex flex-col gap-1 shadow-sm font-sans">
                          <div className="flex justify-between items-center text-[10px] text-slate-400 font-bold mb-1">
                            <span className="text-slate-300 font-extrabold capitalize">{sender}</span>
                            <span>{timestampStr}</span>
                          </div>
                          <p className="text-xs text-slate-200 leading-relaxed font-sans font-medium whitespace-pre-wrap">
                            {renderMessageText(evt.payload.text || "")}
                          </p>
                        </div>
                      );
                  }
                })
              )}
            </div>
            
            {/* Feed Provenance labels */}
            <div className="bg-slate-950/90 border-t border-slate-850 px-4 py-2 flex items-center justify-between text-[10px] text-slate-500 rounded-b-xl">
              <div className="flex items-center gap-1.5">
                <RefreshCw className="h-3 w-3 text-slate-600" />
                <span>Active WebSockets live synchronization</span>
              </div>
            </div>
          </div>

          {/* Affected Parties Panel */}
          <div className="bg-slate-900 border border-slate-850 rounded-xl p-5 flex flex-col gap-4">
            <div className="flex items-center justify-between">
              <h2 className="font-bold text-sm text-white">Affected Importers (BoL Provenance)</h2>
              <span className="px-1.5 py-0.5 rounded bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 text-[9px] font-bold uppercase tracking-wider">
                Live DB
              </span>
            </div>
            
            <div className="space-y-3 max-h-[200px] overflow-y-auto custom-scrollbar pr-1">
              {snapshot.affected_parties.length === 0 ? (
                <p className="text-slate-500 text-xs italic text-center py-4">
                  No affected importers identified yet.
                </p>
              ) : (
                snapshot.affected_parties.map((party, idx) => (
                  <div key={idx} className="bg-slate-950 border border-slate-850 p-3 rounded-lg flex justify-between items-start gap-4">
                    <div className="space-y-1">
                      <div className="text-xs font-bold text-slate-200">{party.importer_name}</div>
                      <div className="text-[10px] text-slate-400">Cargo: {party.cargo_desc || "General Cargo"}</div>
                      <div className="text-[10px] text-slate-500">Basis: {party.basis}</div>
                    </div>
                    <div className="text-right space-y-1 flex-shrink-0">
                      <span className={`inline-block px-1.5 py-0.5 rounded text-[8px] font-bold uppercase border ${
                        party.inferred 
                          ? "bg-amber-500/10 text-amber-400 border-amber-500/20" 
                          : "bg-emerald-500/10 text-emerald-400 border-emerald-500/20"
                      }`}>
                        {party.inferred ? "Inferred" : "Fact"}
                      </span>
                      {party.bol_ref && (
                        <div className="text-[9px] text-slate-500 font-mono">BoL: {party.bol_ref}</div>
                      )}
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>

        </div>
      </div>
    </main>
  );
}
