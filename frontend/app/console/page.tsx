"use client";

import { useEffect, useState, useRef } from "react";
import {
  MessageSquare,
  ShieldCheck,
  ShieldAlert,
  Clock,
  ExternalLink,
  CheckCircle2,
  XCircle,
  RefreshCw,
  Info,
} from "lucide-react";
import maplibregl from "maplibre-gl";
import { Logo } from "@/components/Logo";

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

export default function Console() {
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
          ? "w-8 h-8 rounded-full flex items-center justify-center cursor-pointer vessel-pulse-marker"
          : "w-5 h-5 rounded-full border border-action/60 bg-surface/80 flex items-center justify-center cursor-pointer hover:bg-action transition-colors";

        // Insert mini ship icon
        el.innerHTML = `<svg xmlns="http://www.w3.org/2000/svg" width="${isDisrupted ? 16 : 10}" height="${isDisrupted ? 16 : 10}" viewBox="0 0 24 24" fill="none" stroke="${isDisrupted ? '#ffffff' : '#5b8def'}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M2 21h20"/><path d="M19.3 14.8C21.1 13.5 22 11.7 22 10c0-3.9-3.1-7-7-7-2 0-3.8.8-5.2 2.2L3 12v6h6l6.8-6.8c1.4-1.4 3.2-2.2 5.2-2.2z"/></svg>`;

        // Configure Popup details (inline-styled — injected raw HTML, dark palette)
        const popup = new maplibregl.Popup({ offset: 15 }).setHTML(`
          <div style="font-family:var(--font-hanken),sans-serif; font-size:12px; line-height:1.5;">
            <div style="font-weight:700; color:#eef2f7; display:flex; align-items:center; gap:6px;">
              <span style="width:7px; height:7px; border-radius:50%; background:${isDisrupted ? '#f0635f' : '#3fdca0'};"></span>
              ${v.name}
            </div>
            <div style="color:#8b9aac; font-family:var(--font-jetbrains),monospace; font-size:11px; margin-top:4px;">MMSI ${v.mmsi}</div>
            <div style="color:#8b9aac; font-size:11px;">Destination: ${v.destination || 'N/A'}</div>
            <div style="color:#8b9aac; font-family:var(--font-jetbrains),monospace; font-size:11px;">SOG ${v.sog} kn · COG ${v.cog}°</div>
            ${isDisrupted ? '<div style="color:#f0635f; font-weight:700; margin-top:5px; font-size:11px;">⚠ INCIDENT VESSEL</div>' : ''}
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
            essential: true,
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
                coordinates: [[...anchorage.polygon.map((p: any) => [p[1], p[0]]), [anchorage.polygon[0][1], anchorage.polygon[0][0]]]],
              },
              properties: {},
            });
          } else {
            // Add source and layer
            map.addSource(sourceId, {
              type: "geojson",
              data: {
                type: "Feature",
                geometry: {
                  type: "Polygon",
                  coordinates: [[...anchorage.polygon.map((p: any) => [p[1], p[0]]), [anchorage.polygon[0][1], anchorage.polygon[0][0]]]],
                },
                properties: {},
              },
            });

            map.addLayer({
              id: layerId,
              type: "fill",
              source: sourceId,
              layout: {},
              paint: {
                "fill-color": "#f2b441",
                "fill-opacity": 0.08,
                "fill-outline-color": "#f2b441",
              },
            });

            // Add border layer
            map.addLayer({
              id: `${layerId}-border`,
              type: "line",
              source: sourceId,
              layout: {},
              paint: {
                "line-color": "#f2b441",
                "line-width": 1.5,
                "line-dasharray": [3, 2],
              },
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
      bearing: 15,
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
                  phase: parsed.payload.phase,
                },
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
            payload: { sender: "System", text: event.data },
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
        option_id: selectedDecisionOption,
      };

      const res = await fetch(`${apiBaseUrl}/incidents/${snapshot.incident.id}/decision`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(payload),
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
      return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
    } catch (e) {
      return "";
    }
  };

  // Phase tracker display items
  const phases = [
    { key: "detected", name: "Detection" },
    { key: "negotiating", name: "Negotiation" },
    { key: "options_collected", name: "Options" },
    { key: "evaluating", name: "Evaluating" },
    { key: "awaiting_approval", name: "Approval Gate" },
    { key: "approved", name: "Approved" },
    { key: "rejected", name: "Rejected" },
  ];

  // Helper to get active step index
  const activePhase = snapshot.incident?.phase || "detected";
  const activeIndex = phases.findIndex(p => p.key === activePhase);
  const isResolved = activePhase === "approved" || activePhase === "rejected";

  // Steps to render: hide the resolution steps unless one is the active phase
  const visiblePhases = phases.filter(p => {
    const isSpecial = p.key === "approved" || p.key === "rejected";
    return !isSpecial || activePhase === p.key;
  });

  // Render handoff arrow message formatter
  const renderMessageText = (text: string) => {
    // Parse @mentions and replace with colored spans
    const parts = text.split(/(@\w+|@\[\[.*?\]\])/g);
    return parts.map((part, index) => {
      if (part.startsWith("@")) {
        return (
          <span
            key={index}
            className="text-[#8fb2f5] bg-[#142235] px-1.5 py-0.5 rounded font-mono text-[11px]"
          >
            {part}
          </span>
        );
      }
      return part;
    });
  };

  // Status pill state for the BAND CONNECTED indicator
  const isLive = status.includes("Live");

  return (
    <main className="min-h-screen bg-console text-ink font-sans">
      {/* App top bar */}
      <header className="sticky top-0 z-20 flex items-center justify-between gap-4 px-5 md:px-6 py-3.5 border-b border-line-4 bg-topbar/95 backdrop-blur">
        <div className="flex items-center gap-4 min-w-0">
          <Logo size={30} wordClassName="text-base" nodeFill="#0d131b" />
          <div className="hidden md:block w-px h-5 bg-[#23303f]" />
          <div className="hidden md:flex items-center gap-2 font-mono text-xs text-mute min-w-0">
            <span className="text-faint">incident</span>
            <span className="text-ink font-semibold">
              {snapshot.incident ? `#${snapshot.incident.id}` : "—"}
            </span>
            <span className="text-[#2b3a4c]">/</span>
            <span className="truncate">{snapshot.event?.port || "No active incident"}</span>
          </div>
        </div>

        <div className="flex items-center gap-2.5">
          {/* LIVE AIS — vessel data source */}
          <div className="hidden sm:flex items-center gap-2 bg-live/[0.08] border border-live/25 px-3 py-1.5 rounded-lg">
            <span className="relative w-[7px] h-[7px]">
              <span className="absolute inset-0 rounded-full bg-live" />
              <span className="absolute inset-0 rounded-full bg-live animate-fr-pulse" />
            </span>
            <span className="font-mono text-[11px] text-live font-semibold">LIVE AIS</span>
          </div>

          {/* BAND CONNECTED — websocket state */}
          <div
            className={`flex items-center gap-2 px-3 py-1.5 rounded-lg border ${
              isLive
                ? "bg-action/[0.08] border-action/25"
                : "bg-warn/[0.08] border-warn/25"
            }`}
          >
            <span
              className={`w-[7px] h-[7px] rounded-full animate-fr-blink ${isLive ? "bg-action" : "bg-warn"}`}
            />
            <span
              className={`font-mono text-[11px] font-semibold ${isLive ? "text-[#8fb2f5]" : "text-warn"}`}
            >
              {isLive ? "BAND CONNECTED" : "RECONNECTING"}
            </span>
          </div>

          <button
            onClick={fetchActiveIncident}
            title="Refresh data"
            className="w-[34px] h-[34px] rounded-lg bg-[#15202c] border border-[#24323f] flex items-center justify-center text-mute hover:text-ink transition-colors"
          >
            <RefreshCw className="h-4 w-4" />
          </button>
        </div>
      </header>

      {/* Phase stepper */}
      <div className="px-5 md:px-6 py-4 border-b border-line-4 bg-console overflow-x-auto">
        <div className="flex items-center gap-0 min-w-max">
          {visiblePhases.map((p, i) => {
            const fullIdx = phases.findIndex(x => x.key === p.key);
            const isCompleted = fullIdx < activeIndex || isResolved;
            const isActive = fullIdx === activeIndex && !isResolved;
            const isApprovedStep = p.key === "approved";
            const isRejectedStep = p.key === "rejected";

            // accent: approved=action, rejected=alert, otherwise live
            const accentText = isRejectedStep ? "text-alert" : isApprovedStep ? "text-action" : "text-live";
            const circleCls = isCompleted || isApprovedStep
              ? isRejectedStep
                ? "bg-alert/15 border-alert text-alert"
                : isApprovedStep
                  ? "bg-action/15 border-action text-action"
                  : "bg-live/15 border-live text-live"
              : isActive
                ? "bg-action/15 border-action text-action animate-fr-blink"
                : "bg-panel border-line-3 text-faint";

            return (
              <div key={p.key} className="flex items-center">
                <div className="flex items-center gap-2.5 pr-2">
                  <div className={`w-5 h-5 rounded-full border-[1.5px] flex items-center justify-center text-[11px] font-bold ${circleCls}`}>
                    {isCompleted || isApprovedStep || isRejectedStep ? (isRejectedStep ? "✕" : "✓") : fullIdx + 1}
                  </div>
                  <span
                    className={`text-[13px] font-semibold whitespace-nowrap ${
                      isActive ? "text-ink" : isCompleted ? "text-ink-2" : isApprovedStep || isRejectedStep ? accentText : "text-faint"
                    }`}
                  >
                    {p.name}
                  </span>
                </div>
                {i < visiblePhases.length - 1 && (
                  <div className={`h-px w-8 sm:w-12 mx-2 ${fullIdx < activeIndex || isResolved ? "bg-gradient-to-r from-live to-[#2a7a5f]" : "bg-line-3"}`} />
                )}
              </div>
            );
          })}
          <div className="flex-1" />
          <div className="font-mono text-[11px] text-faint whitespace-nowrap pl-4">
            phase · <span className={isResolved ? (activePhase === "approved" ? "text-action" : "text-alert") : "text-live"}>{activePhase}</span>
          </div>
        </div>
      </div>

      {/* Body grid */}
      <div className="grid grid-cols-1 xl:grid-cols-[1.55fr_1fr] gap-px bg-line-4">
        {/* LEFT COLUMN */}
        <div className="bg-console p-4 md:p-5 flex flex-col gap-4">
          {/* Incident + meter */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
            {/* Incident target */}
            <div className="bg-surface border border-line-3 rounded-2xl p-4">
              <div className="flex items-center gap-2 mb-3 flex-wrap">
                {snapshot.event?.severity && (
                  <span className="font-mono text-[9px] tracking-label text-alert bg-[#2a1416] border border-[#5a2326] px-1.5 py-0.5 rounded font-bold uppercase">
                    {snapshot.event.severity} severity
                  </span>
                )}
                {snapshot.event?.type && (
                  <span className="font-mono text-[9px] tracking-wider text-mute uppercase">
                    {snapshot.event.type.replace(/_/g, " ")}
                  </span>
                )}
              </div>
              <div className="font-mono text-[10px] text-faint tracking-wider">INCIDENT TARGET</div>
              <div className="text-xl font-extrabold tracking-tight mt-1.5 leading-tight">
                {snapshot.event ? snapshot.event.vessel : "No active incident"}
              </div>
              {snapshot.event && (
                <div className="text-mute text-[11px] mt-2 font-mono leading-relaxed">
                  MMSI {snapshot.event.mmsi} · detected {formatTime(snapshot.event.detected_at)}
                </div>
              )}
            </div>

            {/* D&D accruing meter */}
            <div className="rounded-2xl p-4 relative overflow-hidden border border-[#4a2326]" style={{ background: "linear-gradient(155deg,#1a1012,#10161f)" }}>
              <div className="font-mono text-[9px] tracking-wider text-[#f2a0a0]">D&amp;D COST OF INACTION · ACCRUING</div>
              <div className="font-mono text-[32px] font-bold text-alert tracking-tight mt-2 leading-none tabular-nums">
                ${dollarAccumulator.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
              </div>
              <div className="text-[11px] mt-2.5 font-mono text-[#9c7f80] leading-relaxed">
                published Maersk U.S. demurrage tariff
              </div>
            </div>
          </div>

          {/* Map */}
          <div className="bg-panel border border-line-3 rounded-2xl overflow-hidden relative">
            <div ref={mapContainerRef} className="w-full h-[300px] md:h-[340px]" />

            {/* overlay: anchorage label */}
            <div className="absolute top-3.5 left-3.5 font-mono text-[10px] text-[#6b7c90] tracking-wider pointer-events-none">
              {snapshot.event?.port ? `${snapshot.event.port.toUpperCase()} · ANCHORAGE` : "AWAITING DISRUPTION SIGNAL"}
            </div>

            {/* overlay: live reporting pill */}
            <div className="absolute bottom-3 left-3.5 flex items-center gap-2 bg-panel/70 backdrop-blur border border-[#1d3a30] px-2.5 py-1.5 rounded-lg">
              <span className="w-1.5 h-1.5 rounded-full bg-live" />
              <span className="font-mono text-[10px] text-live">Vessel reporting · satellite stream</span>
            </div>
            <div className="absolute bottom-3 right-3.5 font-mono text-[9px] text-[#3c4a5a] pointer-events-none">
              MapLibre GL · CartoDB
            </div>
          </div>

          {/* Recovery options matrix */}
          <div className="bg-surface border border-line-3 rounded-2xl p-4 md:p-5">
            <div className="flex items-center justify-between mb-4 gap-3 flex-wrap">
              <div className="flex items-center gap-2.5">
                <span className="text-[15px] font-bold">Recovery options</span>
                <span className="font-mono text-[10px] text-mute bg-[#15202c] border border-[#243140] px-2 py-0.5 rounded">
                  demurrage-grounded
                </span>
              </div>
              <span className="font-mono text-[10px] text-action">TARIFF PROVENANCE ↗</span>
            </div>

            {/* header */}
            <div className="grid grid-cols-[1.1fr_0.9fr_0.7fr_1.7fr] gap-0 font-mono text-[9px] tracking-wider text-faint uppercase pb-2.5 border-b border-line-4">
              <div>Proposer · strategy</div>
              <div>Feasibility</div>
              <div className="text-right">ETA Δ</div>
              <div className="text-right">D&amp;D cost Δ · rationale</div>
            </div>

            {snapshot.options.length === 0 ? (
              <div className="py-6 text-faint italic text-center text-xs">
                Waiting for agents to propose tariff-grounded recovery options…
              </div>
            ) : (
              snapshot.options.map((opt) => {
                const isRecommended = snapshot.recommendation?.option_id === opt.id;
                const feas = opt.feasibility?.toLowerCase();
                const feasColor = feas === "high" ? "text-live" : feas === "medium" ? "text-warn" : "text-alert";
                const etaColor = opt.eta_delta_hours <= 0 ? "text-ink-2" : opt.eta_delta_hours >= 100 ? "text-alert" : "text-warn";

                return (
                  <div key={opt.id}>
                    <div
                      className={`grid grid-cols-[1.1fr_0.9fr_0.7fr_1.7fr] gap-0 items-center ${
                        isRecommended
                          ? "px-3 py-3.5 mt-2 -mx-3 bg-[#0f1a16] border border-[#1f4a3a] rounded-xl"
                          : "py-3.5 border-b border-hair"
                      }`}
                    >
                      <div>
                        <div className="flex items-center gap-2">
                          <span className={`w-1.5 h-1.5 rounded-full ${opt.proposer === "logistics" ? "bg-live" : "bg-warn"}`} />
                          <span className="text-xs font-semibold capitalize">{opt.proposer}</span>
                        </div>
                        <div className={`font-mono text-[13px] font-bold mt-1.5 uppercase ${isRecommended ? "text-live" : "text-ink-2"}`}>
                          {opt.type}
                        </div>
                      </div>
                      <div className={`text-xs font-semibold ${feasColor}`}>{opt.feasibility}</div>
                      <div className={`text-right font-mono text-[13px] ${etaColor}`}>
                        {opt.eta_delta_hours > 0 ? `+${opt.eta_delta_hours}` : opt.eta_delta_hours} h
                      </div>
                      <div className="text-right">
                        <span className={`font-mono text-[13px] font-bold ${opt.cost_delta !== null ? (isRecommended ? "text-ink" : feas === "low" ? "text-alert" : "text-ink-2") : "text-faint"}`}>
                          {opt.cost_delta !== null
                            ? `$${opt.cost_delta.toLocaleString("en-US", { minimumFractionDigits: 2 })}`
                            : "—"}
                        </span>
                        <div className="text-[11px] text-mute-2 mt-1 truncate" title={opt.rationale || ""}>
                          {opt.rationale || "no rationale"}
                        </div>
                        {opt.source_url && (
                          <a
                            href={opt.source_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1 mt-1 font-mono text-[9px] text-action hover:underline"
                          >
                            tariff page <ExternalLink className="h-2.5 w-2.5" />
                          </a>
                        )}
                      </div>
                    </div>
                    {isRecommended && (
                      <div className="flex items-center gap-2 pt-2 pl-3">
                        <span className="font-mono text-[9px] text-live bg-[#0f1a16] border border-[#1f4a3a] px-2 py-0.5 rounded font-bold">
                          ★ RECOMMENDED{typeof snapshot.recommendation?.vote_score === "number" ? ` · QUORUM ${snapshot.recommendation.vote_score.toFixed(2)}` : ""}
                        </span>
                        {snapshot.recommendation?.contested && (
                          <span className="font-mono text-[9px] text-alert bg-[#2a1416] border border-[#5a2326] px-2 py-0.5 rounded font-bold">
                            CONTESTED
                          </span>
                        )}
                      </div>
                    )}
                  </div>
                );
              })
            )}
          </div>
        </div>

        {/* RIGHT COLUMN */}
        <div className="bg-console p-4 md:p-5 flex flex-col gap-4">
          {/* Human gate — approval */}
          {snapshot.incident && activePhase === "awaiting_approval" && (
            <div className="rounded-2xl p-4 md:p-5 border border-action/40 animate-fr-rise" style={{ background: "linear-gradient(160deg,#0f1622,#10161f)" }}>
              <div className="flex items-center gap-2.5 border-b border-line-4 pb-3">
                <ShieldCheck className="h-6 w-6 text-action" />
                <div>
                  <h2 className="text-base font-bold text-ink">Ops Manager approval gate</h2>
                  <p className="text-[11px] text-mute">Review the recommendation and authorize recovery</p>
                </div>
              </div>

              {snapshot.recommendation && (
                <div className="bg-action/[0.06] border border-action/20 p-4 rounded-xl flex flex-col gap-2.5 mt-4">
                  <div className="flex items-center justify-between flex-wrap gap-2">
                    <span className="font-mono text-[10px] uppercase font-bold text-action tracking-wider flex items-center gap-1.5">
                      Top recommendation
                      {typeof snapshot.recommendation.vote_score === "number" && (
                        <span className="px-1.5 py-0.5 rounded bg-action/10 text-[#8fb2f5] border border-action/20 text-[9px] font-bold normal-case tracking-normal">
                          quorum {snapshot.recommendation.vote_score.toFixed(2)}
                        </span>
                      )}
                    </span>
                    {snapshot.recommendation.contested && (
                      <span className="flex items-center gap-1 px-2 py-0.5 rounded bg-alert/15 text-alert border border-alert/25 text-[9px] font-bold">
                        <ShieldAlert className="h-3 w-3" />
                        CONTESTED
                      </span>
                    )}
                  </div>

                  <div className="flex justify-between items-center">
                    <div className="text-base font-bold text-ink flex items-center gap-2">
                      <span className="px-2.5 py-0.5 rounded bg-action text-white font-bold text-xs uppercase">
                        {snapshot.recommendation.type}
                      </span>
                      <span className="text-ink-2 text-sm">by {snapshot.recommendation.proposer}</span>
                    </div>
                    <div className="text-right">
                      <div className="text-[9px] text-faint font-mono">ETA Δ</div>
                      <div className="text-sm font-bold text-ink-2 font-mono">+{snapshot.recommendation.eta_delta_hours} h</div>
                    </div>
                  </div>

                  <p className="text-xs text-ink-3 italic border-l-2 border-action/50 pl-3">
                    &quot;{snapshot.recommendation.rationale}&quot;
                  </p>
                </div>
              )}

              {/* Recorded dissent */}
              {snapshot.dissent && (
                <div className="bg-alert/[0.06] border border-alert/25 p-4 rounded-xl flex flex-col gap-2.5 mt-3">
                  <div className="font-mono text-[10px] uppercase font-bold text-alert tracking-wider flex items-center gap-1.5">
                    <ShieldAlert className="h-3.5 w-3.5" />
                    Recorded adversarial dissent
                  </div>
                  <p className="text-xs text-ink-3 leading-relaxed">{snapshot.dissent.objection}</p>
                  <div className="flex items-center gap-2 text-[10px]">
                    <span className="px-1.5 py-0.5 bg-alert/10 text-alert border border-alert/20 font-bold rounded font-mono">
                      Material: {snapshot.dissent.material ? "YES" : "NO"}
                    </span>
                  </div>
                </div>
              )}

              {/* Action form */}
              <div className="flex flex-col gap-2.5 mt-4">
                <label className="text-xs font-semibold text-mute">Decision rationale / comments</label>
                <textarea
                  value={decisionReason}
                  onChange={(e) => setDecisionReason(e.target.value)}
                  placeholder="State your operational justification for authorization / rejection…"
                  className="bg-panel border border-line-3 p-3 rounded-xl text-xs h-20 text-ink placeholder-faint focus:outline-none focus:border-action resize-none font-sans"
                />
              </div>

              <div className="grid grid-cols-2 gap-3 pt-3">
                <button
                  onClick={() => handleDecision("approve")}
                  disabled={submittingDecision || !decisionReason}
                  className="py-2.5 rounded-xl text-xs font-bold bg-live/90 hover:bg-live disabled:bg-[#15202c] disabled:text-faint text-[#06231a] flex items-center justify-center gap-1.5 transition-colors"
                >
                  <CheckCircle2 className="h-4 w-4" />
                  Approve plan
                </button>
                <button
                  onClick={() => handleDecision("reject")}
                  disabled={submittingDecision || !decisionReason}
                  className="py-2.5 rounded-xl text-xs font-bold bg-alert/90 hover:bg-alert disabled:bg-[#15202c] disabled:text-faint text-white flex items-center justify-center gap-1.5 transition-colors"
                >
                  <XCircle className="h-4 w-4" />
                  Reject &amp; escalate
                </button>
              </div>
            </div>
          )}

          {/* Locked decision */}
          {snapshot.incident && isResolved && (
            <div
              className="rounded-2xl p-4 md:p-5 flex flex-col gap-3.5 border"
              style={{
                background: activePhase === "approved" ? "linear-gradient(160deg,#0f1a16,#10161f)" : "linear-gradient(160deg,#1a1012,#10161f)",
                borderColor: activePhase === "approved" ? "#1f4a3a" : "#5a2326",
              }}
            >
              <div className="flex items-center gap-2.5">
                <div
                  className={`w-[30px] h-[30px] rounded-full border-[1.5px] flex items-center justify-center text-[15px] ${
                    activePhase === "approved" ? "bg-live/15 border-live text-live" : "bg-alert/15 border-alert text-alert"
                  }`}
                >
                  {activePhase === "approved" ? "✓" : "✕"}
                </div>
                <div>
                  <div className="text-base font-bold capitalize">Plan {activePhase}</div>
                  <div className="text-xs text-mute">Operational gate locked &amp; executed</div>
                </div>
              </div>
              <div className="bg-panel border border-line-4 rounded-xl p-3.5">
                <div className="font-mono text-[9px] tracking-wider text-faint">HUMAN DECISION LOG</div>
                <div className="text-[13px] text-ink-2 mt-1.5 italic">
                  &quot;Authorization submitted by Ops Manager. Phase advanced.&quot;
                </div>
              </div>
              <a
                href={`${apiBaseUrl}/incidents/${snapshot.incident.id}/dossier`}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center justify-center gap-2 py-3 rounded-xl text-xs font-semibold bg-[#15202c] hover:bg-[#1b2836] border border-[#2b3a4c] text-[#8fb2f5] font-mono transition-colors"
              >
                <ExternalLink className="h-4 w-4" />
                Download audit dossier
              </a>
            </div>
          )}

          {/* Band room feed */}
          <div className="bg-surface border border-line-3 rounded-2xl flex flex-col h-[480px]">
            <div className="p-4 border-b border-line-4 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <MessageSquare className="h-4 w-4 text-action" />
                <h2 className="font-bold text-[15px]">Band room feed</h2>
              </div>
              <span className="font-mono text-[9px] text-live flex items-center gap-1.5">
                <span className="w-[5px] h-[5px] rounded-full bg-live animate-fr-blink" />
                SYNC
              </span>
            </div>

            <div className="flex-1 overflow-y-auto p-4 space-y-3 custom-scrollbar">
              {wsEvents.length === 0 ? (
                <div className="h-full flex flex-col items-center justify-center text-faint gap-2">
                  <Info className="h-8 w-8 text-line-3 animate-fr-blink" />
                  <p className="text-xs italic text-center">Waiting for Band room activity…</p>
                </div>
              ) : (
                wsEvents.map((evt, i) => {
                  const timestampStr = formatTime(evt.ts);

                  switch (evt.kind) {
                    case "room_created":
                      return (
                        <div key={i} className="bg-action/[0.06] border border-action/20 p-3.5 rounded-xl flex flex-col gap-1.5">
                          <div className="flex justify-between items-center font-mono text-[10px] text-action font-bold uppercase tracking-wider">
                            <span>Room opened</span>
                            <span className="text-faint">{timestampStr}</span>
                          </div>
                          <div className="text-xs font-bold text-ink">
                            Incident room created for <span className="text-[#8fb2f5]">{evt.payload.vessel}</span> @ {evt.payload.port}
                          </div>
                          <div className="font-mono text-[10px] text-faint">incident #{evt.payload.incident_id}</div>
                        </div>
                      );

                    case "agent_recruited":
                      return (
                        <div key={i} className="bg-panel border border-line-4 p-3 rounded-xl flex items-center justify-between">
                          <div className="flex items-center gap-2.5">
                            <div className="w-7 h-7 rounded-lg bg-[#142235] border border-action/25 flex items-center justify-center font-mono text-[11px] font-bold text-action uppercase">
                              {evt.payload.role?.slice(0, 2)}
                            </div>
                            <div>
                              <div className="text-xs font-semibold capitalize">{evt.payload.role} joined</div>
                              <div className="font-mono text-[10px] text-faint">framework · {evt.payload.framework || "Agent"}</div>
                            </div>
                          </div>
                          <span className="font-mono text-[9px] text-live bg-[#0f1a16] border border-[#1f4a3a] px-2 py-1 rounded font-bold uppercase">
                            Joined
                          </span>
                        </div>
                      );

                    case "option_added":
                      return (
                        <div key={i} className="border-l-2 border-warn bg-[#1a160d] rounded-r-xl p-3 flex flex-col gap-1.5">
                          <div className="flex justify-between items-center font-mono text-[10px] text-warn font-bold uppercase tracking-wider">
                            <span>Option proposed</span>
                            <span className="text-mute">{timestampStr}</span>
                          </div>
                          <div className="flex justify-between items-baseline">
                            <span className="text-sm font-bold uppercase text-ink">{evt.payload.type}</span>
                            <span className="font-mono text-sm font-bold text-warn">
                              {evt.payload.cost_delta !== null && evt.payload.cost_delta !== undefined ? `$${evt.payload.cost_delta.toLocaleString()}` : "—"}
                            </span>
                          </div>
                          <div className="text-[11px] text-mute">
                            by {evt.payload.proposer} · ETA change {evt.payload.eta_delta_hours} hrs
                          </div>
                        </div>
                      );

                    case "phase_change":
                      return (
                        <div key={i} className="flex justify-center my-1">
                          <div className="px-3 py-1 rounded-full bg-panel border border-line-4 text-mute font-mono text-[10px] font-bold tracking-wider uppercase flex items-center gap-1.5">
                            <Clock className="h-3 w-3 text-action" />
                            Phase · <span className="text-ink font-extrabold">{evt.payload.phase}</span>
                          </div>
                        </div>
                      );

                    case "decision":
                      const isApp = evt.payload.action?.toLowerCase() === "approve";
                      return (
                        <div
                          key={i}
                          className={`border p-4 rounded-xl flex flex-col gap-2 ${
                            isApp ? "bg-live/[0.06] border-live/25" : "bg-alert/[0.06] border-alert/25"
                          }`}
                        >
                          <div className="flex justify-between items-center font-mono text-[10px] font-bold uppercase tracking-wider">
                            <span className={isApp ? "text-live" : "text-alert"}>
                              Human gate · {evt.payload.action}d
                            </span>
                            <span className="text-faint">{timestampStr}</span>
                          </div>
                          <div className="text-xs text-ink">
                            <span className="font-bold text-ink-2">{evt.payload.actor}</span>: &quot;{evt.payload.reason}&quot;
                          </div>
                          {evt.payload.option_id && (
                            <div className="font-mono text-[10px] text-faint">target option #{evt.payload.option_id}</div>
                          )}
                        </div>
                      );

                    case "message":
                    default:
                      const sender = evt.payload.sender || "Agent";
                      return (
                        <div key={i} className="py-3 border-b border-hair last:border-b-0">
                          <div className="flex justify-between items-center mb-1.5">
                            <span className="text-xs font-bold text-ink-2 capitalize">{sender}</span>
                            <span className="font-mono text-[10px] text-faint">{timestampStr}</span>
                          </div>
                          <p className="text-xs text-ink-3 leading-relaxed font-sans whitespace-pre-wrap">
                            {renderMessageText(evt.payload.text || "")}
                          </p>
                        </div>
                      );
                  }
                })
              )}
            </div>
          </div>

          {/* Affected importers */}
          <div className="bg-surface border border-line-3 rounded-2xl p-4 md:p-5">
            <div className="flex items-center justify-between mb-3">
              <h2 className="font-bold text-sm">Affected importers</h2>
              <span className="font-mono text-[9px] text-live bg-[#0f1a16] border border-[#1f4a3a] px-2 py-1 rounded font-bold uppercase">
                Live DB
              </span>
            </div>

            <div className="space-y-3 max-h-[210px] overflow-y-auto custom-scrollbar pr-1">
              {snapshot.affected_parties.length === 0 ? (
                <p className="text-faint text-xs italic text-center py-4">No affected importers identified yet.</p>
              ) : (
                snapshot.affected_parties.map((party, idx) => (
                  <div key={idx} className="bg-panel border border-line-4 p-3 rounded-xl">
                    <div className="flex justify-between items-start gap-3">
                      <div className="text-sm font-bold text-ink">{party.importer_name}</div>
                      <span
                        className={`flex-shrink-0 font-mono text-[9px] px-2 py-0.5 rounded font-bold uppercase border ${
                          party.inferred ? "bg-[#1a160d] text-warn border-[#4a3a1a]" : "bg-[#0f1a16] text-live border-[#1f4a3a]"
                        }`}
                      >
                        {party.inferred ? "Inferred" : "Fact"}
                      </span>
                    </div>
                    <div className="text-[11px] text-ink-3 mt-2 leading-relaxed">
                      Cargo: {party.cargo_desc || "General cargo"}
                    </div>
                    {party.bol_ref && (
                      <div className="font-mono text-[10px] text-faint mt-2">BoL · {party.bol_ref}</div>
                    )}
                    {party.basis && (
                      <div className="text-[11px] text-mute-2 mt-2 leading-relaxed border-t border-hair pt-2">
                        Basis: {party.basis}
                      </div>
                    )}
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      </div>

      {/* Agent roster strip — driven by live participants */}
      {snapshot.participants.length > 0 && (
        <div className="border-t border-line-4 bg-topbar px-5 md:px-6 py-3.5 flex items-center gap-3.5 flex-wrap">
          <span className="font-mono text-[10px] tracking-wider text-faint uppercase">Collaborating via Band</span>
          <div className="flex gap-2 flex-wrap">
            {snapshot.participants.map((p, idx) => (
              <span
                key={idx}
                className="font-mono text-[11px] text-ink-3 bg-surface border border-line-3 px-2.5 py-1 rounded-lg"
              >
                {p.role} <span className="text-faint">· {p.framework}</span>
              </span>
            ))}
          </div>
        </div>
      )}
    </main>
  );
}
