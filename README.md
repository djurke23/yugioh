# 🃏 Yu-Gi-Oh! Srbija — Cenovnik, Poređenje & Meta Tier Lista

Objedinjeni web cenovnik Yu-Gi-Oh! TCG proizvoda u Srbiji koji spaja ponude iz **15 prodavnica i KP izloga** na jednom mestu — sa pravim slikama proizvoda, direktnim linkovima, poređenjem najnižih cena i kompletnom **S / A / B / C / K Meta Tier listom špilova**.

🌐 **Live sajt (GitHub Pages):** https://djurke23.github.io/yugioh/

---

## ✨ Glavne funkcionalnosti

- **⚖️ Poređenje cena („gde je najjeftinije”)**
  - Grupisani proizvodi sa automatskim prikazom najniže cene, najjeftinije prodavnice, raspona cena i uštede u RSD i %.
  - Klik na proizvod otvara modal sa svim ponudama rangiranim od `#1 NAJJEFTINIJE` naviše i direktnim dugmetom za kupovinu (`Kupi direktno ↗`).
  - Filteri: pretraga, kategorija, Meta Tier, prodavnica, maksimalna cena, **Samo na stanju**, **Samo poređenje (2+ sajta)**, **Na popustu** i **Bez KP oglasa**.
- **🗂️ Kompletna kategorizacija (8 kategorija)**
  - Structure Deckovi • Booster Packovi & Blisteri • Booster Boxovi (24) • Tinovi & Mega-Pack • Legendary, Tuckbox & Special • God, Chronicles & Starter • Custom Deckovi (KP) • Dodaci (Sleeves, Card Case & Playmat).
- **🏆 Meta Tier Lista (S / A / B / C / K) & 3x Structure Deck Kalkulator**
  - Vizuelna Tier tabla sa ocenom snage (`/10`), prednostima, slabostima, ključnim kartama/staples-ima i najnižim cenama u Srbiji.
  - **3x Structure Deck Kalkulator** — tačan iznos za 3 kopije svakog Structure Decka kod najjeftinijeg prodavca + pregled najvažnijih staples karata u kutiji (*Ash Blossom, Infinite Impermanence, Nibiru, Droll, Evenly Matched*).
- **📋 Tabela svih ponuda & 🏪 Direktorijum prodavnica**
  - Sortabilna tabela svih 450+ ponuda sa prikazom razlike u odnosu na najnižu cenu i stanja na lageru.
  - Pregled svih 15 prodavnica sa brojem dostupnih artikala i brojem `#1 Najjeftinije` pobeda.
- **★ Lista želja & ✓ Moja kolekcija (`localStorage`)**
  - Automatski izračunava najjeftiniji plan kupovine grupisan po prodavnicama i čuva sve lokalno u browseru.
- **🌙 Tamna i svetla tema** + potpuno responzivan prikaz za desktop i mobilni.

---

## 🏪 Obuhvaćene prodavnice (15)

| Prodavnica / Izlog | Tip |
| --- | --- |
| `gnom.rs` | Online prodavnica |
| `games.rs` | Prodavnica (radnje + online) |
| `games4you.rs` | Online prodavnica |
| `delfi.rs` | Knjižara / Online |
| `yugocards.rs` | Specijalizovana YGO prodavnica |
| `kraken.rs` | Online prodavnica |
| `cardvault.rs` | Specijalizovana TCG prodavnica |
| `Klub Crni Zmaj` | TCG Klub & Webshop (Beograd) |
| `heaventcg.shop` | Online prodavnica |
| `dicearena.rs` | Online prodavnica |
| `ananas.rs` | Marketplace |
| `computerland.rs` | Prodavnica |
| `Plixter (KP)` | KupujemProdajem prodavac |
| `Aleksandar Bombek (KP)` | KupujemProdajem prodavac (Beograd) |
| `KP Oglasi (BG/LO)` | Ostali KupujemProdajem oglasi |

---

## 📁 Struktura projekta

```text
.
├── index.html               # Glavna stranica aplikacije
├── styles.css               # Dizajn sistem (tamna/svetla tema, responzivni layout)
├── app.js                   # Logika poređenja, filtera, Meta Tier liste i liste želja
├── data.js                  # Generisana baza ponuda, prodavnica, slika i Meta podataka
└── scripts/
    ├── generate_data.py     # Skripta za spajanje izvora, verifikaciju slika i build data.js
    └── live_catalog.py      # Ažurni podaci, lageri i direktni URL-ovi iz prodavnica
```

---

## 🚀 Pokretanje lokalno

Projekat je čista statička web aplikacija bez build koraka:

```bash
# 1. Direktno otvori index.html u browseru, ili pokreni lokalni server:
python3 -m http.server 8765
# zatim otvori http://localhost:8765
```

### Ažuriranje cena / dodavanje novih ponuda

Dodaj ili izmeni stavke u `scripts/live_catalog.py`, pa regeneriši `data.js`:

```bash
PYTHONPATH=scripts python3 scripts/generate_data.py
```

---

## ℹ️ Napomena

Cene su izražene u **RSD** i prikupljene iz javnih izloga prodavnica. Slike setova i karata koriste [YGOProDeck](https://ygoprodeck.com/) CDN. Projekat je nezavisan i nije povezan sa kompanijom Konami.
