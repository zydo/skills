// Evaluated in the specimen page. FontFaceSet.ready can resolve even after a
// download failed. Check the requested faces separately, including subsets.
(async () => {
  const samples = new Map();
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    const element = node.parentElement;
    if (!node.data.trim() || !element?.getClientRects().length) continue;
    const css = getComputedStyle(element);
    if (css.visibility !== "visible") continue;
    const family = css.fontFamily.match(/^(?:"[^"]*"|'[^']*'|[^,]+)/)[0].trim();
    const key = [css.fontStyle, css.fontWeight, "16px", family].join(" ");
    if (!samples.has(key)) {
      samples.set(key, {
        family,
        style: css.fontStyle,
        weight: Number(css.fontWeight),
        chars: new Set(),
      });
    }
    const { chars } = samples.get(key);
    for (const char of node.data.trim()) chars.add(char);
  }

  function supports(weight, descriptor) {
    const [min, max = min] = descriptor
      .replace("normal", "400")
      .replace("bold", "700")
      .split(/\s+/)
      .map(Number);
    return min <= weight && weight <= max;
  }
  const normalize = (name) => name.replace(/^['"]|['"]$/g, "").toLowerCase();
  async function check(spec, { family, style, weight, chars }) {
    try {
      const faces = await document.fonts.load(spec, [...chars].join(""));
      if (
        faces.length &&
        faces.every(
          (face) =>
            face.status === "loaded" &&
            normalize(face.family) === normalize(family) &&
            face.style === style &&
            supports(weight, face.weight),
        )
      )
        return null;
    } catch {
      // Report a rejected load alongside missing faces and synthesized styles.
    }
    return spec;
  }
  if (!samples.size) return "no visible text to verify";
  const checks = [...samples].map(([spec, sample]) => check(spec, sample));
  const missing = await Promise.race([
    Promise.all(checks).then((results) => results.filter(Boolean)),
    new Promise((resolve) =>
      setTimeout(() => resolve(["font load timed out"]), 20000),
    ),
  ]);
  return missing.length ? missing.join(", ") : true;
})();
