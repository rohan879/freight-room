// "Convene" mark — a room enclosing three connected agent nodes; the top node
// lights when the room is live. From .docs/design (Direction A, primary).

export function ConveneMark({
  size = 32,
  accent = "#3fdca0",
  nodeFill = "#0d131b",
  spoke = "#3a6a8f",
  ring = "#8593a6",
}: {
  size?: number;
  accent?: string;
  nodeFill?: string;
  spoke?: string;
  ring?: string;
}) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" fill="none" aria-hidden="true">
      <rect x="2.5" y="2.5" width="27" height="27" rx="8.5" stroke={accent} strokeWidth="2" />
      <line x1="16" y1="11" x2="11" y2="21" stroke={spoke} strokeWidth="1.6" />
      <line x1="16" y1="11" x2="21" y2="21" stroke={spoke} strokeWidth="1.6" />
      <line x1="11" y1="21" x2="21" y2="21" stroke={spoke} strokeWidth="1.6" />
      <circle cx="16" cy="11" r="3" fill={accent} />
      <circle cx="11" cy="21" r="2.4" fill={nodeFill} stroke="#7d8da0" strokeWidth="1.6" />
      <circle cx="21" cy="21" r="2.4" fill={nodeFill} stroke={ring} strokeWidth="1.6" />
    </svg>
  );
}

export function Logo({
  size = 30,
  className = "",
  wordClassName = "text-base",
  nodeFill,
}: {
  size?: number;
  className?: string;
  wordClassName?: string;
  nodeFill?: string;
}) {
  return (
    <div className={`flex items-center gap-2.5 ${className}`}>
      <ConveneMark size={size} nodeFill={nodeFill} />
      <span className={`font-extrabold tracking-tight ${wordClassName}`}>
        Freight<span className="text-live">Room</span>
      </span>
    </div>
  );
}
