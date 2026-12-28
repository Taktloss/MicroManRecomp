// Makes a picture fit to itself, so that it can lie beside itself without a seam.

const ANTEIL = 8;                   // the rim that is blended: one part in so many

const SEITE = 1024;                 // most pixels of an own picture across: four times what the game takes, for the HD textures

/** {vorher: [width, height] to load a picture of this size in, nachher(b, h): to bring what nahtlos made of it to}: as
 *  much larger than in the game as the picture itself, although the rim is gone. passend: nahtlos comes between. */
export function masse(breite, hoehe, passend) {
  const lang = Math.max(breite, hoehe), k = Math.min(1, (passend ? SEITE * ANTEIL / (ANTEIL - 1) : SEITE) / lang);
  const mal = (b, h, f) => [Math.max(1, Math.round(b * f)), Math.max(1, Math.round(h * f))];
  const ziel = [SEITE, SEITE / 2, SEITE / 4].find((s) => s <= lang) ?? 0;
  return { vorher: mal(breite, hoehe, k), nachher: (b, h) => mal(b, h, Math.max(1, ziel / Math.max(b, h))) };
}

/** {daten, b, h} of RGBA bytes: smaller by the rim, whose colours go over into those of the other side. */
export function nahtlos({ daten, b, h }) {
  return quer(quer({ daten, b, h }, true), false);
}

function quer({ daten, b, h }, breite) {
  const lang = breite ? b : h, rand = Math.floor(lang / ANTEIL);
  if (!rand) return { daten, b, h };
  const [nb, nh] = breite ? [b - rand, h] : [b, h - rand], aus = new Uint8ClampedArray(nb * nh * 4);
  const schritt = breite ? (lang - rand) * 4 : (lang - rand) * b * 4;         // to the place on the other side
  for (let y = 0; y < nh; y++) for (let x = 0; x < nb; x++) {
    const von = (y * b + x) * 4, nach = (y * nb + x) * 4, i = breite ? x : y;
    if (i >= rand) { for (let k = 0; k < 4; k++) aus[nach + k] = daten[von + k]; continue; }
    const hier = (i + 0.5) / rand, p = daten[von + 3] * hier, q = daten[von + schritt + 3] * (1 - hier), deckt = p + q;
    for (let k = 0; k < 3; k++) aus[nach + k] = deckt ? (daten[von + k] * p + daten[von + schritt + k] * q) / deckt : 0;
    aus[nach + 3] = deckt;
  }
  return { daten: aus, b: nb, h: nh };
}
