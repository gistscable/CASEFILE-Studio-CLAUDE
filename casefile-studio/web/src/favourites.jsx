import React from "react";
import { Star } from "lucide-react";
import { favouritesFirst, onlyFavourites } from "./favOrder.js";

export { favouritesFirst, onlyFavourites };

// v0.4.89 Your favourites (favourites.py): star a transition, filter, effect, sticker, caption style,
// music track or sound effect and it comes first (and under "★ Favourites") in every project. One list
// for the whole app, kept on the server like the presets; every panel shares one copy and sees a star
// at once. Starring is optimistic: the star lights straight away and goes back if the save fails.

export const FAV_KINDS = ["transition", "look", "effect", "sticker", "caption", "music", "sfx"];
const EMPTY = Object.fromEntries(FAV_KINDS.map((k) => [k, []]));
let cache = null;
let loading = null;
const subs = new Set();
const emit = () => subs.forEach((f) => f(cache));

export function loadFavourites(force = false) {
  if (cache && !force) return Promise.resolve(cache);
  if (!loading)
    loading = fetch("/api/favourites", { credentials: "same-origin" })
      .then((r) => (r.ok ? r.json() : {}))
      .then((d) => {
        cache = { ...EMPTY, ...(d.favourites || {}) };
        emit();
        return cache;
      })
      .catch(() => {
        cache = cache || { ...EMPTY };
        emit();
        return cache;
      })
      .finally(() => {
        loading = null;
      });
  return loading;
}

export async function setFavourite(kind, id, on) {
  const before = cache || { ...EMPTY };
  const rest = (before[kind] || []).filter((x) => x !== id);
  cache = { ...before, [kind]: on ? [...rest, id] : rest };
  emit();
  try {
    const r = await fetch(`/api/favourites/${kind}`, {
      method: "PUT",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id, on }),
    });
    const d = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(d?.detail || "Could not save the favourite.");
    cache = { ...EMPTY, ...(d.favourites || {}) };
    emit();
  } catch (e) {
    cache = before;
    emit();
    throw e;
  }
}

/** { ids, has(id), toggle(id) } for one kind. */
export function useFavourites(kind) {
  const [all, setAll] = React.useState(cache);
  React.useEffect(() => {
    subs.add(setAll);
    loadFavourites();
    return () => subs.delete(setAll);
  }, []);
  const ids = (all && all[kind]) || [];
  const set = React.useMemo(() => new Set(ids), [ids.join("\u0001")]);
  return {
    ids,
    has: (id) => set.has(id),
    toggle: (id) => setFavourite(kind, id, !set.has(id)).catch(() => {}),
  };
}

/** The star button. It sits beside the item (never inside another button). */
export function FavStar({ on, label, onToggle, className = "" }) {
  return (
    <button
      type="button"
      className={`fav-star ${on ? "on" : ""} ${className}`}
      aria-label={on ? `Remove ${label} from favourites` : `Add ${label} to favourites`}
      aria-pressed={on}
      title={on ? "In your favourites: click to remove" : "Add to your favourites: it comes first next time"}
      onClick={(e) => {
        e.stopPropagation();
        e.preventDefault();
        onToggle();
      }}
    >
      <Star size={12} strokeWidth={2.2} fill={on ? "currentColor" : "none"} />
    </button>
  );
}

/** A tile with its star in the corner: <FavCell fav={fav} id=… label=…><button className="cc-tile">…</button></FavCell> */
export function FavCell({ fav, id, label, children, corner = "left" }) {
  return (
    <div className={`fav-cell fav-${corner} ${fav.has(id) ? "is-fav" : ""}`}>
      {children}
      <FavStar on={fav.has(id)} label={label} onToggle={() => fav.toggle(id)} />
    </div>
  );
}
