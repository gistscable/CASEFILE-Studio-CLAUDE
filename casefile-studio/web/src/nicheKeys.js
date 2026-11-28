// v0.4.83 Keyboard moves on the niche cards (NichePicker.jsx): a radio group laid out in columns.

// the step a key makes: +-1 along a row, +-cols up and down, "first"/"last" for Home and End; null for other keys
export function nicheStep(key, cols = 2) {
  return { ArrowRight: 1, ArrowDown: cols, ArrowLeft: -1, ArrowUp: -cols, Home: "first", End: "last" }[key] ?? null;
}

// the card a key moves to from card i of n (it stays inside the list); null when the key is not a move
export function nicheMove(key, i, n, cols = 2) {
  const step = nicheStep(key, cols);
  if (step === null || n <= 0) return null;
  if (step === "first") return 0;
  if (step === "last") return n - 1;
  const j = i + step;
  return j < 0 || j > n - 1 ? i : j;
}
