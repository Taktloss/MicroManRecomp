# Rennkamera (2026-12-27, RATMAZE1, 3 Runden, 3669 Proben der GTE-Matrix)
- Auge = -R^-1 T, direkt in Weltkoordinaten. H = 512, Bildmitte (256, 128), x der Matrix mit 1,5 gestreckt: Bild 4:3, senkrecht 2*atan(128/512) = 28,1 Grad.
- Auge ueber der Figur 3686, waagrecht 2381 bis 2516 daneben, Neigung 56,4 Grad, Blickrichtung fest -45 Grad (x+, y-). Sie dreht sich NICHT mit der Fahrt.
- Chunk 5: {u16 Abstand waagrecht, u16 Hoehe, s16 Richtung (4096 = Kreis, 512 = 45 Grad), 0}. Neue Strecken: base.CAMERA = 2457, 3686, 512 auf allen Vorlagen.
- Nicht gemessen: Huegel. Einzelne Proben (hoch -508) sind Matrizen anderer Objekte.
