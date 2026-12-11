# ICT-Academie Arcade in de browser

De echte Python/pygame-arcade, omgezet naar WebAssembly met **pygbag**.

- `game/` = kopie van de arcade-code (`main`, `tetris`, `spaceshooter`, `pulsar`, `startoss`, `more_games`)
- `game/main.py` = de web-starter: draait `App` uit `main/main.py` met een `await` per frame
  (dat heeft een browser nodig). Multiplayer toont "ONLY ON THE REAL ARCADE".
- `game/main/config.json` = web-instellingen (geen fullscreen, geen GPIO, geen gedeelde scores)

## Opnieuw bouwen na een wijziging

1. Kopieer de nieuwe code uit `picade/` naar `game/` (niet `game/main.py` en `game/main/config.json` overschrijven).
2. Bouw:

```powershell
pip install pygbag
python -m pygbag --build --ume_block 0 --title "ICT-Academie Arcade" game
```

3. Kopieer `game/build/web/index.html`, `game.apk`, `game.tar.gz` en `favicon.png` naar de map `arcade/` van de portfolio.

## Let op

- Testen lukt niet via `http://localhost:...`: pygbag zoekt dan een lokale ontwikkel-CDN.
  Gebruik `http://127.0.0.1:...` of de echte website (bv. GitHub Pages).
- Python en pygame worden geladen van `pygame-web.github.io`, dus de bezoeker heeft internet nodig.
