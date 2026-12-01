# Garmin MCP – návod na inštaláciu

Tento doplnok spustí v Home Assistante server [garmin_mcp](https://github.com/Taxuspt/garmin_mcp),
cez ktorý Claude číta tvoje Garmin dáta a vytvára a plánuje tréningy (tie sa potom
synchronizujú do hodiniek). Claude sa k nemu dostane cez tvoj Nabu Casa, takže
funguje na webe aj v mobile. Nepotrebuješ Cloudflare ani vlastnú doménu.

Celé to zaberie asi 15 minút. Väčšinu času HA zostavuje doplnok.

---

## Krok 1: Pridaj repozitár s doplnkom

1. V HA otvor **Settings → Add-ons → Add-on Store**.
2. Vpravo hore klikni na **⋮ → Repositories**.
3. Vlož adresu `https://github.com/Fedesko/ha-garmin-mcp` a klikni **Add**, potom **Close**.
4. Obnov stránku (F5). Dole sa objaví sekcia **Garmin MCP for Home Assistant**.

> Ak si zvolil ručné kopírovanie namiesto GitHubu, pozri časť
> „Ručná inštalácia“ na konci návodu a potom pokračuj krokom 2.

## Krok 2: Nainštaluj doplnok

1. Klikni na **Garmin MCP** → **Install**. Na HA Green to trvá 5 až 10 minút,
   lebo sa doplnok zostavuje priamo u teba.
2. Nespúšťaj ho ešte.

## Krok 3: Zadaj Garmin prihlasovacie údaje

1. Prepni na kartu **Configuration**.
2. Vyplň **Garmin e-mail** a **Garmin password** (tie isté ako do aplikácie Garmin Connect).
3. **Tool set** nechaj na `all`, ak chceš mať všetko. Ak by bol Claude pomalý,
   daj `workouts` (tréningy a kalendár) alebo `health` (zdravotné dáta).
4. Klikni **Save**.

Heslo zostane len v nastaveniach doplnku na tvojom HA. Nikam inam sa neposiela,
okrem prihlásenia priamo do Garminu.

## Krok 4: Spusti doplnok a prihlás sa do Garminu

1. Na karte **Info** zapni **Start on boot** a **Watchdog**, potom klikni **Start**.
2. Prepni na kartu **Log** a počkaj pár sekúnd.
   - Ak vidíš `Garmin sign-in OK`, pokračuj krokom 5.
   - Ak vidíš `Garmin asks for a verification (MFA) code`, Garmin ti poslal kód
     e-mailom alebo do aplikácie. Zadaj ho takto:
     1. Otvor **Developer tools → Actions**.
     2. Vyber akciu **Home Assistant Supervisor: Write data to add-on stdin**
        (`hassio.addon_stdin`).
     3. Prepni na **YAML mode** a vlož (číslo nahraď svojím kódom):
        ```yaml
        action: hassio.addon_stdin
        data:
          addon: 12e55da6_garmin_mcp
          input: "123456"
        ```
        Presný názov doplnku (`…_garmin_mcp`) vidíš v adrese stránky doplnku v prehliadači.
     4. Klikni **Perform action**. V logu by sa malo objaviť `Garmin sign-in OK`.
   - Kód môžeš poslať aj Claudovi do chatu a on ho zadá za teba.

Prihlásenie vydrží asi 6 mesiacov. Potom stačí doplnok reštartovať a prípadne
znova zadať kód.

## Krok 5: Reštartuj Home Assistant

Doplnok pri prvom spustení nainštaluje malú integráciu **Garmin MCP Proxy**
(v logu uvidíš veľký rámik `RESTART Home Assistant`).

1. **Settings → System → ⏻ (vpravo hore) → Restart Home Assistant**.
2. Počkaj, kým sa HA znova načíta (asi 1 až 2 minúty).

## Krok 6: Pridaj integráciu Garmin MCP Proxy

1. **Settings → Devices & services → + Add integration**.
2. Vyhľadaj **Garmin MCP Proxy** a klikni **Submit**.
3. V notifikáciách (zvonček vľavo dole) sa objaví **Garmin MCP connector** s adresou
   v tvare `https://….ui.nabu.casa/api/webhook/garmin_mcp_…`.

**Táto adresa je ako heslo.** Kto ju má, môže pracovať s tvojím Garmin účtom.
Nikomu ju neposielaj.

## Krok 7: Pridaj konektor do Claude

1. Na [claude.ai](https://claude.ai) otvor **Settings → Connectors**.
2. Klikni **Add custom connector**.
3. Názov: `Garmin`, URL: adresa z notifikácie. Ostatné nechaj prázdne.
4. Klikni **Add**. Konektor sa automaticky objaví aj v mobilnej aplikácii.

Hotovo. Skús Claudovi napísať napríklad: „Aké boli moje posledné 3 aktivity?“
alebo „Naplánuj mi na štvrtok intervalový beh 6 × 400 m.“

---

## Ako to funguje

```
Claude ──HTTPS──> Nabu Casa ──> Home Assistant (webhook s tajným kódom)
                                     │ pridá interný token
                                     ▼
                           doplnok Garmin MCP (port 8000, len vnútri HA)
                                     │
                                     ▼
                               Garmin Connect
```

- Doplnok nemá žiadny port otvorený do siete ani do internetu.
- Integrácia prijíma len požiadavky na tajnú adresu a posiela ich do doplnku
  s interným tokenom. Bez neho doplnok požiadavku odmietne.
- Garmin prihlasovacie tokeny sú uložené v súkromnom priečinku doplnku.

## Časté problémy

| Problém | Riešenie |
|---|---|
| V logu `Fill in 'Garmin e-mail'…` | Vyplň údaje na karte Configuration a doplnok reštartuj. |
| V logu `Garmin sign-in failed` | Skontroluj e-mail a heslo. Pri `Too many requests` počkaj 15 minút a reštartuj doplnok. |
| Integrácia hlási „Start the Garmin MCP add-on first“ | Spusti doplnok, reštartuj HA a skús znova. |
| Claude hlási chybu pripojenia | Over, že doplnok beží a že Nabu Casa remote access je zapnutý (Settings → Home Assistant Cloud). |
| Chcem novú tajnú adresu (napr. unikla) | V doplnku nie je tlačidlo: požiadaj Clauda, alebo zmaž súbor `/data/secrets.json` doplnku. Potom reštartuj doplnok aj HA a v Claude konektor odstráň a pridaj s novou adresou. |

## Ručná inštalácia (bez GitHubu)

1. Nainštaluj si doplnok **Samba share** alebo použi **Studio Code Server**, ktorý už máš.
2. Skopíruj celý priečinok `garmin_mcp` do priečinka **/addons** v HA
   (v Sambe je to zdieľaný priečinok `addons`).
3. V **Add-on Store → ⋮ → Check for updates** a obnov stránku.
   Doplnok sa objaví v sekcii **Local add-ons**.
4. Pokračuj krokom 2. Názov doplnku pre MFA krok je `local_garmin_mcp`.
