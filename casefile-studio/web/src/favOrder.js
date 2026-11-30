// v0.4.89 Favourites order (pure, so it can be tested without a browser).

/** The list with the favourites first (in the order they were starred), the rest in their own order.
 *  `fav` is { ids } (the starred ids of one kind). */
export function favouritesFirst(list, idOf, fav) {
  const ids = fav?.ids || [];
  if (!ids.length) return list;
  const rank = new Map(ids.map((id, i) => [id, i]));
  const top = list.filter((x) => rank.has(idOf(x))).sort((a, b) => rank.get(idOf(a)) - rank.get(idOf(b)));
  return [...top, ...list.filter((x) => !rank.has(idOf(x)))];
}

/** Only the favourites, in the order they were starred. */
export function onlyFavourites(list, idOf, fav) {
  const ids = fav?.ids || [];
  const rank = new Map(ids.map((id, i) => [id, i]));
  return list.filter((x) => rank.has(idOf(x))).sort((a, b) => rank.get(idOf(a)) - rank.get(idOf(b)));
}
