import Link from "next/link";
import { ConveneMark } from "@/components/Logo";

// Submission landing — design zone "04 / Submission landing".
// Static server component. Links point only to things that exist:
// the live console (/console), the public repo, and (if configured) the demo video.

export const metadata = {
  title: "Freight Room — cross-company supply-chain disruption war room",
  description:
    "When a vessel stalls, a room of agents convenes across frameworks through Band, negotiates a cost-grounded recovery plan, and hands a human one decision to approve.",
};

const REPO_URL = "https://github.com/rohan879/freight-room";
const DEMO_VIDEO_URL = process.env.NEXT_PUBLIC_DEMO_VIDEO_URL || "";

const STEPS = [
  {
    n: "01 · DETECT",
    color: "text-live",
    title: "Live AIS sentinel",
    body: "An always-on agent watches real vessel positions and raises a typed disruption event the moment a ship dwells at anchor.",
  },
  {
    n: "02 · CONVENE",
    color: "text-action",
    title: "Recruit through Band",
    body: "It opens a room and recruits — at runtime — only the agents the incident needs, across LangGraph, PydanticAI and CrewAI.",
  },
  {
    n: "03 · NEGOTIATE",
    color: "text-warn",
    title: "Cost-grounded options",
    body: "Agents propose, cost each against the real Maersk demurrage tariff, dispute charges, then vote with an adversarial dissent check.",
  },
  {
    n: "04 · DECIDE",
    color: "text-alert",
    title: "One human gate",
    body: "A manager approves in-room; a one-page audit dossier exports straight from the Band room history.",
  },
];

const STATS = [
  { value: "7", accent: false, label: "agents · 3 frameworks" },
  { value: "100%", accent: true, label: "real, provenanced data" },
  { value: "1", accent: false, label: "human approval gate" },
];

export default function Landing() {
  return (
    <main className="min-h-screen bg-void text-ink font-sans">
      <div
        className="border-b border-line-2"
        style={{ background: "radial-gradient(130% 90% at 50% -10%,#11202b,#080c11 60%)" }}
      >
        {/* nav */}
        <nav className="flex items-center justify-between px-5 md:px-9 py-5 border-b border-[#14202c]">
          <div className="flex items-center gap-2.5">
            <ConveneMark size={28} nodeFill="#080c11" />
            <div className="text-base font-extrabold tracking-tight">
              Freight<span className="text-live">Room</span>
            </div>
          </div>
          <div className="flex items-center gap-5 md:gap-6 text-[13px] text-mute">
            <a href="#how-it-works" className="hidden sm:inline hover:text-ink transition-colors">How it works</a>
            <a href="#provenance" className="hidden sm:inline hover:text-ink transition-colors">Provenance</a>
            <Link
              href="/console"
              className="bg-live text-[#06231a] font-bold px-4 py-2 rounded-lg text-[13px] hover:brightness-110 transition"
            >
              Open console
            </Link>
          </div>
        </nav>

        {/* hero */}
        <div className="px-5 md:px-9 pt-16 md:pt-20 pb-14 md:pb-16 text-center">
          <div className="inline-flex items-center gap-2 bg-[#0f1a16] border border-[#1d3a30] px-3.5 py-1.5 rounded-full font-mono text-[11px] text-live mb-7">
            <span className="w-1.5 h-1.5 rounded-full bg-live animate-fr-blink" />
            BAND OF AGENTS · TRACK 1 · ENTERPRISE WORKFLOWS
          </div>
          <h1 className="text-[34px] md:text-[44px] leading-[1.12] font-extrabold tracking-tight max-w-[900px] mx-auto text-balance">
            When a vessel stalls, a room of agents convenes{" "}
            <span className="text-live">and resolves it before you wake up.</span>
          </h1>
          <p className="text-base md:text-lg text-[#9aa8ba] max-w-[680px] mx-auto mt-6 leading-relaxed">
            Freight Room detects supply-chain disruptions from live AIS, recruits the right agents across
            frameworks through Band, negotiates a cost-grounded recovery plan, and hands a human one decision
            to approve. Every figure traced to a real source.
          </p>

          <div className="flex flex-col sm:flex-row gap-3.5 justify-center mt-8">
            {DEMO_VIDEO_URL ? (
              <>
                <a
                  href={DEMO_VIDEO_URL}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="bg-live text-[#06231a] font-bold px-6 py-3.5 rounded-xl text-[15px] hover:brightness-110 transition"
                >
                  ▶ Watch the 3-min demo
                </a>
                <Link
                  href="/console"
                  className="bg-surface border border-[#2b3a4c] text-ink-2 font-semibold px-6 py-3.5 rounded-xl text-[15px] hover:bg-raised transition"
                >
                  Open the live console
                </Link>
              </>
            ) : (
              <>
                <Link
                  href="/console"
                  className="bg-live text-[#06231a] font-bold px-6 py-3.5 rounded-xl text-[15px] hover:brightness-110 transition"
                >
                  Open the live console
                </Link>
                <a
                  href={REPO_URL}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="bg-surface border border-[#2b3a4c] text-ink-2 font-semibold px-6 py-3.5 rounded-xl text-[15px] hover:bg-raised transition"
                >
                  View source on GitHub
                </a>
              </>
            )}
          </div>

          {/* stat strip */}
          <div className="flex justify-center items-stretch gap-8 md:gap-12 mt-14 flex-wrap">
            {STATS.map((s, i) => (
              <div key={s.label} className="flex items-stretch gap-8 md:gap-12">
                {i > 0 && <div className="w-px bg-line-2 self-stretch" />}
                <div>
                  <div className={`font-mono text-[28px] md:text-[30px] font-bold ${s.accent ? "text-live" : "text-ink"}`}>
                    {s.value}
                  </div>
                  <div className="text-[13px] text-mute-2 mt-1">{s.label}</div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* how it works */}
      <section id="how-it-works" className="px-5 md:px-9 py-16 max-w-[1200px] mx-auto">
        <div className="font-mono text-[11px] tracking-kicker text-faint-2 uppercase mb-6">
          How it works
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {STEPS.map((step) => (
            <div key={step.n} className="bg-[#0d141c] border border-line-4 rounded-2xl p-5">
              <div className={`font-mono text-[11px] ${step.color}`}>{step.n}</div>
              <div className="text-base font-bold mt-3">{step.title}</div>
              <div className="text-[13px] text-mute mt-2 leading-relaxed">{step.body}</div>
            </div>
          ))}
        </div>

        {/* partner strip */}
        <div className="flex items-center justify-center gap-x-7 gap-y-2 mt-10 pt-8 border-t border-[#14202c] flex-wrap font-mono text-xs text-faint">
          <span className="text-mute-2">Built on</span>
          <span className="text-ink-3">Band</span>
          <span className="text-[#2b3a4c]">/</span>
          <span className="text-ink-3">AI/ML API</span>
          <span className="text-[#2b3a4c]">/</span>
          <span className="text-ink-3">Featherless</span>
          <span className="text-[#2b3a4c]">/</span>
          <span className="text-ink-3">LangGraph · CrewAI · PydanticAI</span>
        </div>
      </section>

      {/* provenance */}
      <section id="provenance" className="px-5 md:px-9 pb-20 max-w-[1200px] mx-auto">
        <div className="bg-surface border border-line rounded-2xl p-6 md:p-8">
          <div className="font-mono text-[11px] tracking-kicker text-faint-2 uppercase mb-4">
            Data provenance · C1
          </div>
          <p className="text-sm text-ink-3 leading-relaxed max-w-[760px]">
            Vessel positions are live AIS (aisstream.io). Affected importers come from public U.S. Customs
            bills of lading (19 CFR §103.31); pre-arrival associations are flagged{" "}
            <span className="font-mono text-warn">inferred</span>. Demurrage &amp; detention costs use the
            published Maersk U.S. import demurrage tariff. Agent rationales are model-generated and labelled
            as such. No data is fabricated.
          </p>
          <div className="mt-6 flex flex-wrap gap-3">
            <Link
              href="/console"
              className="inline-flex items-center gap-2 bg-live text-[#06231a] font-bold px-5 py-2.5 rounded-xl text-sm hover:brightness-110 transition"
            >
              Open the live console →
            </Link>
            <a
              href={REPO_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-2 bg-[#15202c] border border-[#2b3a4c] text-ink-2 font-semibold px-5 py-2.5 rounded-xl text-sm hover:bg-raised transition"
            >
              View source
            </a>
          </div>
        </div>

        <div className="text-center font-mono text-[11px] text-[#3c4a5a] mt-12">
          Freight Room · cross-company supply-chain disruption war room · Band of Agents 2026
        </div>
      </section>
    </main>
  );
}
