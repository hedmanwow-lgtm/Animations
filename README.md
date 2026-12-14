# Animations – GS-karaktärer i Blender

Alla karaktärer byggs av samma bas (`characters/toonlib.py`) så att de får samma tecknade 3D-stil:
stort huvud, stora öron och ögon, knubbiga former. Varje karaktär är en liten fil med parametrar.

## Företagskläder (`outfit`)
| outfit   | Plagg | Logga |
|----------|-------|-------|
| `hoodie` | Grå hoodie | Stor vit GS-logga mitt på bröstet |
| `tshirt` | Svart T-shirt | Vit GS-logga på bröstet |
| `shirt`  | Vit skjorta | Liten svart GS-logga på höger sida av bröstet (sett framifrån) |

## Köra
```
blender --background --python characters/johan.py -- --render            # hoodie
blender --background --python characters/johan.py -- --render --outfit shirt
blender --background --python characters/johan.py -- --render --fast     # snabba testbilder
```
Skriptet sparar `blend/johan.blend` och bilder i `renders/`. Kräver Blender 4.2 eller senare (testat med 5.3).

## Filer
- `characters/toonlib.py` – gemensam bas: kropp, ansikte, kläder, ljus, kameror
- `characters/johan.py` – Johan (smal och skranglig, flintskallig, blågrå ögon)
- `assets/gs_logo.png` – GS-loggan som mask (färgen sätts i materialet), skapas av `tools/make_logo.py`
- `blend/johan.blend` – färdig scen att öppna i Blender

## Ny karaktär
Kopiera `johan.py`, byt namn och parametrar (längd, `slim`, hudton, ögonfärg, `outfit` …).
