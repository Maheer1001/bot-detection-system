/** Records every challenge the local-mode page stores, so the demo recorder can read its solution. */
window.__challenges = [];
const originalSet = Map.prototype.set;
Map.prototype.set = function (key, value) {
  if (value && typeof value === 'object' && 'solution' in value && 'variant' in value) {
    window.__challenges.push({ variant: value.variant, solution: value.solution });
  }
  return originalSet.call(this, key, value);
};
