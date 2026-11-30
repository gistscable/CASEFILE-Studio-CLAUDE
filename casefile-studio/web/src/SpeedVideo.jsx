import React from "react";
import { Gauge } from "lucide-react";
import { SPEEDS, MAX_AUDIBLE, cleanSpeed, savedSpeed, saveSpeed, speedLabel } from "./speed.js";

// v0.4.89 A row of speed buttons (1× 2× 3× 4× 6× 8×). `compact` shows a small menu instead.
export function SpeedButtons({ value, onChange, label = "Playback speed", compact = false }) {
  const v = cleanSpeed(value);
  if (compact)
    return (
      <label className={`speed-pick ${v !== 1 ? "fast" : ""}`} title={`${label} (Shift + > faster, Shift + < slower)`}>
        <Gauge size={13} />
        <select aria-label={label} value={v} onChange={(e) => onChange(cleanSpeed(e.target.value))}>
          {SPEEDS.map((s) => (
            <option key={s} value={s}>{speedLabel(s)}</option>
          ))}
        </select>
      </label>
    );
  return (
    <div className="speed-row" role="group" aria-label={label}>
      <Gauge size={13} aria-hidden="true" />
      {SPEEDS.map((s) => (
        <button key={s} type="button" className={v === s ? "on" : ""} aria-pressed={v === s} aria-label={`${label} ${speedLabel(s)}`} onClick={() => onChange(s)}>
          {speedLabel(s)}
        </button>
      ))}
      {v > MAX_AUDIBLE && <small>picture only</small>}
    </div>
  );
}

// v0.4.89 A <video> with speed buttons under it, for reviewing: the rendered video, a Re-cut, a source
// clip. The speed you pick is remembered for every review player (and next time).
export const SpeedVideo = React.forwardRef(function SpeedVideo({ className = "", onLoadedMetadata, ...props }, outer) {
  const inner = React.useRef(null);
  const [rate, setRate] = React.useState(() => savedSpeed("review"));
  const setRef = (el) => {
    inner.current = el;
    if (typeof outer === "function") outer(el);
    else if (outer) outer.current = el;
  };
  const apply = (el, r) => {
    if (!el) return;
    el.defaultPlaybackRate = r; // kept when the source loads again
    el.playbackRate = r;
  };
  React.useEffect(() => apply(inner.current, rate), [rate]);
  return (
    <div className={`speed-video ${className}`}>
      <video
        ref={setRef}
        {...props}
        onLoadedMetadata={(e) => {
          apply(e.currentTarget, rate);
          onLoadedMetadata?.(e);
        }}
      />
      <SpeedButtons
        value={rate}
        label="Watch speed"
        onChange={(r) => {
          setRate(r);
          saveSpeed("review", r);
        }}
      />
    </div>
  );
});
