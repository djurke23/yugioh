#!/usr/bin/env python3
"""
Builds the unified Yu-Gi-Oh! Srbija dataset (data.js) by merging:
  - Yu-Gi-Oh-Cenovnik-3.html (265 offers across 11 shops)
  - Yu-Gi-Oh-Final.html (120 offers incl. ananas.rs, computerland.rs, KP sellers, extra gnom/heaventcg deals)
  - Klub Crni Zmaj exact stock counts from the Excel spreadsheet
  - Official YGOProDeck set & ace monster artwork URLs (verified HTTP 200)
  - Comprehensive 2026 Yu-Gi-Oh! TCG Meta Tier List (S / A / B / C / K)
"""
import json
import re
import urllib.request
from concurrent.futures import ThreadPoolExecutor

# Exact Crni Zmaj stock counts from Excel sheet "8_Crni Zmaj 40 na stanju"
CRNI_ZMAJ_STOCK = {
    "legendary arc-v decks": 3,
    "legendary modern decks": 3,
    "the chronicles deck - spirit charmers": 3,
    "realm of light structure deck unlimited": 3,
    "fire kings": 1,
    "egyptian god slifer": 3,
    "egyptian god obelisk": 3,
    "legend of the crystal beasts": 1,
    "albaz strike": 3,
    "legendary hero decks": 2,
    "master of pendulum": 3,
    "emperor of darkness": 3,
    "synchron extreme": 3,
    "rise of the true dragons": 3,
    "geargia rampage": 3,
    "starter deck yuya": 3,
    "pegasus starter spanish": 3,
    "joey starter spanish": 2,
    "beyond the brave booster": 17,
    "maze of the muertos booster": 12,
    "phantom revenge booster": 10,
    "doom of dimensions booster": 14,
    "duelist advance booster": 14,
    "alliance insight booster": 11,
    "maze of the masters booster": 5,
    "rage of the abyss booster": 6,
    "crossover breakers booster": 24,
    "valiant smashers booster": 22,
    "tactical masters booster": 21,
    "legacy of destruction booster": 6,
    "duelist nexus booster": 23,
    "wild survivors booster": 18,
    "magnificent monsters": 4,
    "magnificent monsters sealed case": 1,
    "phantom revenge booster box 24": 1,
    "doom of dimensions booster box 24": 1,
    "justice hunters booster box 24": 1,
    "duelist advance booster box 24": 1,
    "crossover breakers booster box 24": 1,
    "duelist nexus booster box 24": 1,
}

SHOPS = [
    {
        "id": "gnom.rs",
        "name": "gnom.rs",
        "type": "Prodavnica",
        "city": "Beograd / Online",
        "url": "https://gnom.rs/kategorija-proizvoda/drustvene-igre/tcg/yu-gi-oh/",
        "searchUrl": "https://gnom.rs/?s={q}&post_type=product",
        "color": "#f59e0b",
        "note": "Česti popusti -10% do -30%, odlične cene za Structure Deckove i Tinove"
    },
    {
        "id": "heaventcg.shop",
        "name": "heaventcg.shop",
        "type": "Prodavnica",
        "city": "Srbija / Online",
        "url": "https://heaventcg.shop/",
        "searchUrl": "https://heaventcg.shop/?s={q}&post_type=product",
        "color": "#38bdf8",
        "note": "Veliki izbor retkih boxova, pojedinačnih Legendary deckova i Speed Duel izdanja"
    },
    {
        "id": "Klub Crni Zmaj",
        "name": "Klub Crni Zmaj",
        "type": "TCG Klub",
        "city": "Beograd",
        "url": "https://www.klubcrnizmaj.com/drustvene-edukativne-igre",
        "searchUrl": "https://www.klubcrnizmaj.com/search/node/{q}",
        "color": "#ef4444",
        "note": "Najjeftiniji pojedinačni boosteri (400-480 RSD) + direktan webshop sa stanjem na lageru"
    },
    {
        "id": "cardvault.rs",
        "name": "cardvault.rs",
        "type": "Prodavnica",
        "city": "Srbija / Online",
        "url": "https://cardvault.rs/yugioh/",
        "searchUrl": "https://cardvault.rs/?s={q}&post_type=product",
        "color": "#10b981",
        "note": "Specijalizovani TCG shop: retki stariji boxovi (Circuit Break, Hidden Arsenal 5, GFTP), Tinovi i Card Case-ovi"
    },
    {
        "id": "delfi.rs",
        "name": "delfi.rs",
        "type": "Knjižara / Online",
        "city": "Srbija (svi gradovi)",
        "url": "https://www.delfi.rs/pretraga?q=yu-gi-oh",
        "searchUrl": "https://www.delfi.rs/pretraga?q={q}",
        "color": "#22c55e",
        "note": "Online popust -15% na nove setove, Rarity Collection V, Tuckboxove i Legendary Deckove"
    },
    {
        "id": "kraken.rs",
        "name": "kraken.rs",
        "type": "Prodavnica",
        "city": "Beograd / Online",
        "url": "https://kraken.rs/",
        "searchUrl": "https://kraken.rs/?s={q}&post_type=product",
        "color": "#a855f7",
        "note": "Najveći izbor Booster Display 24 boxova i povoljni pojedinačni boosteri (500 RSD)"
    },
    {
        "id": "games4you.rs",
        "name": "games4you.rs",
        "type": "Prodavnica",
        "city": "Novi Sad / Online",
        "url": "https://games4you.rs/",
        "searchUrl": "https://games4you.rs/?s={q}&post_type=product",
        "color": "#ec4899",
        "note": "Ogroman izbor pojedinačnih boostera (25+ setova), Star Pack od 150 RSD"
    },
    {
        "id": "games.rs",
        "name": "games.rs",
        "type": "Prodavnica",
        "city": "Srbija (radnje + online)",
        "url": "https://www.games.rs/pretraga?search=yu-gi-oh",
        "searchUrl": "https://www.games.rs/pretraga?search={q}",
        "color": "#f97316",
        "note": "Najnoviji 2026 setovi, Crimson King 1.399 RSD, World Championship 2026 Limited Pack"
    },
    {
        "id": "yugocards.rs",
        "name": "yugocards.rs",
        "type": "Specijalizovana",
        "city": "Srbija / Online",
        "url": "https://yugocards.rs/",
        "searchUrl": "https://yugocards.rs/?s={q}&post_type=product",
        "color": "#eab308",
        "note": "Pre-orderi za Kaiba/Yugi Structure i Maestros, Spirit Charmers -50% (1.200 RSD)"
    },
    {
        "id": "dicearena.rs",
        "name": "dicearena.rs",
        "type": "Prodavnica",
        "city": "Beograd / Online",
        "url": "https://dicearena.rs/",
        "searchUrl": "https://dicearena.rs/?s={q}&post_type=product",
        "color": "#14b8a6",
        "note": "Online popust -15% na odabrane YGO proizvode"
    },
    {
        "id": "Plixter - KupujemProdajem",
        "name": "Plixter (KP)",
        "type": "KP Prodavac",
        "city": "KupujemProdajem",
        "url": "https://www.kupujemprodajem.com/pretraga?keywords=yu-gi-oh+plixter",
        "searchUrl": "https://www.kupujemprodajem.com/pretraga?keywords=yu-gi-oh+{q}",
        "color": "#6366f1",
        "note": "45+ oglasa: gotovi Custom Deckovi, OTS pakovi, Sleeves, Playmatovi i povoljni Boxovi"
    },
    {
        "id": "Aleksandar Bombek - KP",
        "name": "Aleksandar Bombek (KP)",
        "type": "KP Prodavac",
        "city": "Beograd (KP od 2010.)",
        "url": "https://www.kupujemprodajem.com/pretraga?keywords=yu-gi-oh+structure+deck",
        "searchUrl": "https://www.kupujemprodajem.com/pretraga?keywords=yu-gi-oh+{q}",
        "color": "#84cc16",
        "note": "Proveren KP prodavac iz Beograda (član od 2010.), stariji i moderni Structure/Legendary deckovi"
    },
    {
        "id": "ananas.rs",
        "name": "ananas.rs",
        "type": "Marketplace",
        "city": "Srbija / Online",
        "url": "https://ananas.rs/pretraga?query=yu-gi-oh",
        "searchUrl": "https://ananas.rs/pretraga?query=yu-gi-oh+{q}",
        "color": "#f43f5e",
        "note": "Česte akcije i besplatna dostava na odabrane Structure i Legendary pakete"
    },
    {
        "id": "computerland.rs",
        "name": "computerland.rs",
        "type": "Prodavnica",
        "city": "Beograd / Online",
        "url": "https://www.computerlandshop.rs/pretraga/?q=yu-gi-oh",
        "searchUrl": "https://www.computerlandshop.rs/pretraga/?q={q}",
        "color": "#06b6d4",
        "note": "Gaming lanac sa Yu-Gi-Oh! Mega Tinovima"
    },
    {
        "id": "KP Oglasi (BG/LO)",
        "name": "KP Oglasi (BG/LO)",
        "type": "KP Prodavac",
        "city": "Beograd / Loznica",
        "url": "https://www.kupujemprodajem.com/pretraga?keywords=yu-gi-oh",
        "searchUrl": "https://www.kupujemprodajem.com/pretraga?keywords=yu-gi-oh+{q}",
        "color": "#94a3b8",
        "note": "Ostali pojedinačni KupujemProdajem oglasi (često najniže cene za sealed Structure/Tin)"
    },
]

SHOP_ALIASES = {
    "gnom": "gnom.rs",
    "gnom.rs": "gnom.rs",
    "heaventcg": "heaventcg.shop",
    "heaventcg.shop": "heaventcg.shop",
    "kraken": "kraken.rs",
    "kraken.rs": "kraken.rs",
    "crni-zmaj": "Klub Crni Zmaj",
    "Klub Crni Zmaj": "Klub Crni Zmaj",
    "games4you": "games4you.rs",
    "games4you.rs": "games4you.rs",
    "games.rs": "games.rs",
    "delfi": "delfi.rs",
    "delfi.rs": "delfi.rs",
    "dicearena.rs": "dicearena.rs",
    "Yu-GO": "yugocards.rs",
    "Yu-GO! Cards": "yugocards.rs",
    "yugocards.rs": "yugocards.rs",
    "Plixter": "Plixter - KupujemProdajem",
    "Plixter - KupujemProdajem": "Plixter - KupujemProdajem",
    "Aleksandar Bombek - KP": "Aleksandar Bombek - KP",
    "ananas": "ananas.rs",
    "computerland": "computerland.rs",
    "KupujemProdajem-Beograd": "KP Oglasi (BG/LO)",
    "KupujemProdajem-Loznica": "KP Oglasi (BG/LO)",
}

# Verified YGOProDeck Set & Card images
SET_IMG = lambda code: f"https://images.ygoprodeck.com/images/sets/{code}.jpg"
CARD_IMG = lambda cid: f"https://images.ygoprodeck.com/images/cards_cropped/{cid}.jpg"

# Canonical rules: (match_fn, canonical_key, clean_title, category, image_url, meta_id_or_None, tier_or_None)
# Categories:
#   structure-deck | booster-pack | booster-box | tin | legendary-box | starter-god | custom-deck | accessories
def classify_item(raw_name: str, raw_cat: str, shop: str):
    n = raw_name.lower().strip()
    c = (raw_cat or "").lower().strip()
    tags = []

    if "pre-order" in n or "pre-order" in c:
        tags.append("PRE-ORDER")
    if "nema na stanju" in n:
        tags.append("RASPRODATO")
    if re.search(r"\b(german|ger|nemački|nemacki|de)\b", n):
        tags.append("GER")
    if "spanish" in n:
        tags.append("ESP")
    if "all-foil" in n or "all foil" in n:
        tags.append("All-Foil")
    if "1st ed" in n:
        tags.append("1st Ed")
    if "reprint" in n:
        tags.append("Reprint")
    if "blister" in n or "blister" in c:
        tags.append("Blister")
    if "sealed case" in n or "sealed case" in c:
        tags.append("Sealed Case")

    is_box24 = (
        "display 24" in c or "box 24" in n or "display 24" in n or "24 pack" in n
        or ("booster box" in n and "burst protocol" not in n)
        or (c == "booster box" and "el dorado" not in n and "burst protocol" not in n)
    )
    is_tuckbox = "tuckbox" in n or "tuck box" in n or "tuckbox" in c or "3-pack" in n or "3 booster" in n
    is_ger = "GER" in tags
    is_esp = "ESP" in tags

    # --- ACCESSORIES ---
    if any(k in c for k in ["sleeves", "playmat", "top loader", "dodaci", "accessory"]):
        if "slifer, obelisk & ra card case" in n:
            return ("case-egyptian-gods", "Slifer, Obelisk & Ra Card Case", "accessories", SET_IMG("EGS1"), None, None, tags)
        if "slifer, obelisk & ra card sleeves" in n:
            return ("sleeves-egyptian-gods", "Slifer, Obelisk & Ra Card Sleeves", "accessories", SET_IMG("EGO1"), None, None, tags)
        if "albaz" in n and "card case" in n:
            return ("case-albaz-ecclesia", "Albaz – Ecclesia – Tri-Brigade Card Case", "accessories", SET_IMG("SDAZ"), None, None, tags)
        if "gold pride" in n and "card case" in n:
            return ("case-gold-pride", "Gold Pride Super Fan Card Case", "accessories", CARD_IMG(23512906), None, None, tags)
        if "dark magician girl" in n:
            return ("sleeves-dmg", "Dark Magician Girl Sleeves", "accessories", CARD_IMG(38033121), None, None, tags)
        if "yugi kaiba" in n:
            return ("sleeves-yugi-kaiba", "Yugi & Kaiba Sleeves", "accessories", CARD_IMG(46986414), None, None, tags)
        if "dragon shield" in n:
            return ("sleeves-dragon-shield", "Dragon Shield Sleeves (Japanese Size)", "accessories", CARD_IMG(89631139), None, None, tags)
        if "cardback" in n:
            return ("sleeves-cardback", "Yu-Gi-Oh! CardBack Sleeves", "accessories", CARD_IMG(46986414), None, None, tags)
        if "toplouder" in n or "top loader" in c:
            return ("toploaders-25", "Yu-Gi-Oh! Toploaderi (25 kom)", "accessories", CARD_IMG(89631139), None, None, tags)
        if "gold pride" in n:
            return ("playmat-gold-pride", "Gold Pride Playmat", "accessories", CARD_IMG(23512906), None, None, tags)
        if "midterm paradox" in n:
            return ("playmat-midterm-paradox", "Tempest Midterm Paradox Playmat", "accessories", SET_IMG("SGX2"), None, None, tags)
        if "250th ycs" in n:
            return ("playmat-250-ycs", "250th YCS Championship Playmat", "accessories", CARD_IMG(44508094), None, None, tags)
        return ("acc-" + re.sub(r"[^a-z0-9]+", "-", n), raw_name, "accessories", CARD_IMG(46986414), None, None, tags)

    # --- CUSTOM DECKS & LOTS (KP) ---
    if "custom deck" in c or c == "lot":
        custom_map = [
            ("mitsurugi", "custom-mitsurugi", "Mitsurugi Custom Deck", CARD_IMG(19899073), "mitsurugi", "S"),
            ("exosister", "custom-exosister", "Exosister Deck Lot", CARD_IMG(42741437), "exosister", "B"),
            ("cyber dragon", "custom-cyber-dragon", "Cyber Dragon Custom Deck", CARD_IMG(10443957), "cyber-dragon", "B"),
            ("elemental hero", "custom-hero", "Elemental HERO Custom Deck", CARD_IMG(89943723), "hero", "B"),
            ("ancient gear", "custom-ancient-gear", "Ancient Gear Custom Deck", CARD_IMG(51788412), "ancient-gear", "B"),
            ("volcanic", "custom-volcanic", "Volcanic Custom Deck", CARD_IMG(46412900), "volcanic", "B"),
            ("crystal beast", "custom-crystal-beast", "Crystal Beasts Custom Deck", SET_IMG("SDCB"), "crystal-beasts", "C"),
            ("x-saber", "custom-xsaber", "X-Saber Custom Deck", CARD_IMG(52352005), "x-saber", "C"),
            ("red-eyes", "custom-red-eyes", "Red-Eyes Custom Deck", CARD_IMG(74677422), "red-eyes", "C"),
            ("frightfur", "custom-frightfur", "Frightfur (Fluffal) Custom Deck", CARD_IMG(40636712), "frightfur", "C"),
            ("charmer", "custom-charmer", "Charmer Custom Deck", CARD_IMG(48815792), "spirit-charmers", "C"),
            ("fossil", "custom-fossil", "Fossil Fusion Custom Deck", CARD_IMG(96897184), "casual-anime", "C"),
            ("ghostrick", "custom-ghostrick", "Ghostrick Custom Deck", CARD_IMG(53334641), "casual-anime", "C"),
            ("archfiend", "custom-archfiend", "Archfiend Custom Deck", CARD_IMG(70781052), "casual-anime", "C"),
            ("arcana force", "custom-arcana-force", "Arcana Force Custom Deck", CARD_IMG(23846921), "casual-anime", "C"),
            ("alexis", "custom-alexis", "Alexis Rhodes (Cyber Angel) Deck", CARD_IMG(39618799), "casual-anime", "C"),
            ("cloudian", "custom-cloudian", "Cloudian Custom Deck", CARD_IMG(57610714), "casual-anime", "C"),
            ("vehicroid", "custom-vehicroid", "Vehicroid Custom Deck", CARD_IMG(3897065), "casual-anime", "C"),
            ("ojama", "custom-ojama-armed", "Ojama Armed Dragon Deck", CARD_IMG(75906310), "casual-anime", "C"),
        ]
        for kw, key, title, img, mid, tier in custom_map:
            if kw in n:
                return (key, title, "custom-deck", img, mid, tier, tags)

    # --- LEGENDARY INDIVIDUAL DECK PACKS ---
    if "mitsurugi" in n:
        return ("lmd-mitsurugi", "Legendary Modern Decks: Mitsurugi Deck", "legendary-box", CARD_IMG(19899073), "mitsurugi", "S", tags + ["Pojedinačni Deck"])
    if "sky striker" in n:
        return ("lmd-sky-striker", "Legendary Modern Decks: Sky Striker Deck", "legendary-box", CARD_IMG(26077387), "sky-striker", "A", tags + ["Pojedinačni Deck"])
    if "lunalight" in n:
        return ("lavd-lunalight", "Legendary Arc-V: Lunalight Deck", "legendary-box", CARD_IMG(24550676), "lunalight", "B", tags + ["Pojedinačni Deck"])
    if "odd-eyes" in n:
        return ("lavd-odd-eyes", "Legendary Arc-V: Odd-Eyes Deck", "legendary-box", CARD_IMG(16178681), "odd-eyes", "C", tags + ["Pojedinačni Deck"])
    if "speedroid" in n:
        return ("lavd-speedroid", "Legendary Arc-V: Speedroid Deck", "legendary-box", CARD_IMG(82044280), "speedroid", "B", tags + ["Pojedinačni Deck"])
    if "crow deck" in n:
        return ("l5dd-crow", "Legendary 5D's: Crow (Blackwing) Deck", "legendary-box", CARD_IMG(9012916), "blackwing", "B", tags + ["Pojedinačni Deck"])
    if "promo pack" in n and "5d" in n:
        return ("l5dd-promo", "Legendary 5D's Decks: Promo Pack", "booster-pack", SET_IMG("LC05"), None, "K", tags)

    # --- STRUCTURE DECKS ---
    if "blue-eyes white destiny" in n or "blue-eyes destiny" in n or "blue eyes white destiny" in n:
        return ("sd-blue-eyes-white-destiny", "Structure Deck: Blue-Eyes White Destiny", "structure-deck", SET_IMG("SDWD"), "blue-eyes", "S", tags)
    if "saga of blue-eyes" in n:
        return ("sd-saga-blue-eyes", "Structure Deck: Saga of Blue-Eyes White Dragon", "structure-deck", SET_IMG("SDBE"), "blue-eyes", "C", tags)
    if "hero force all-foil" in n:
        return ("sd-hero-force-all-foil", "Hero Force All-Foil Structure Deck", "structure-deck", CARD_IMG(89943723), "hero", "B", tags + ["All-Foil"])
    if "hero force" in n:
        return ("sd-hero-force", "Hero Force Structure Deck", "structure-deck", CARD_IMG(89943723), "hero", "B", tags)
    if "marik structure" in n:
        return ("sd-marik", "Structure Deck: Marik (2027 Reprint)", "structure-deck", SET_IMG("SDMA"), "egyptian-gods", "K", tags)
    if "fire king" in n:
        return ("sd-fire-kings", "Structure Deck: Fire Kings", "structure-deck", SET_IMG("SR14"), "fire-kings", "A", tags)
    if "albaz strike" in n:
        return ("sd-albaz-strike", "Structure Deck: Albaz Strike", "structure-deck", SET_IMG("SDAZ"), "branded-albaz", "A", tags)
    if "crimson king" in n:
        key = "sd-crimson-king-ger" if is_ger else "sd-crimson-king"
        title = "Structure Deck: The Crimson King (GER)" if is_ger else "Structure Deck: The Crimson King"
        return (key, title, "structure-deck", SET_IMG("SDCK"), "crimson-king", "B", tags)
    if "traptrix" in n:
        return ("sd-beware-of-traptrix", "Structure Deck: Beware of Traptrix", "structure-deck", SET_IMG("SDBT"), "traptrix", "B", tags)
    if "dark world" in n:
        return ("sd-dark-world", "Structure Deck: Dark World", "structure-deck", SET_IMG("SR13"), "dark-world", "B", tags)
    if "realm of light" in n:
        return ("sd-realm-of-light", "Structure Deck: Realm of Light (Lightsworn)", "structure-deck", SET_IMG("SDLI"), "lightsworn", "B", tags)
    if "cyber strike" in n:
        return ("sd-cyber-strike", "Structure Deck: Cyber Strike", "structure-deck", SET_IMG("SDCS"), "cyber-dragon", "B", tags)
    if "crystal beast" in n:
        return ("sd-crystal-beasts", "Structure Deck: Legend of the Crystal Beasts", "structure-deck", SET_IMG("SDCB"), "crystal-beasts", "C", tags)
    if "shaddoll showdown" in n:
        return ("sd-shaddoll-showdown", "Structure Deck: Shaddoll Showdown", "structure-deck", SET_IMG("SDSH"), "shaddoll", "B", tags)
    if "mechanized madness" in n:
        return ("sd-mechanized-madness", "Structure Deck: Mechanized Madness (Machina)", "structure-deck", SET_IMG("SR10"), "machina", "C", tags)
    if "emperor of darkness" in n:
        return ("sd-emperor-of-darkness", "Structure Deck: Emperor of Darkness (Monarchs)", "structure-deck", SET_IMG("SR01"), "monarchs", "C", tags)
    if "master of pendulum" in n:
        return ("sd-master-of-pendulum", "Structure Deck: Master of Pendulum", "structure-deck", SET_IMG("SDMP"), "odd-eyes", "C", tags)
    if "pendulum domination" in n:
        return ("sd-pendulum-domination", "Structure Deck: Pendulum Domination (D/D/D)", "structure-deck", SET_IMG("SDPD"), "ddd", "B", tags)
    if "synchron extreme" in n:
        return ("sd-synchron-extreme", "Structure Deck: Synchron Extreme", "structure-deck", SET_IMG("SDSE"), "synchron", "C", tags)
    if "rise of the true dragon" in n:
        return ("sd-rise-of-true-dragons", "Structure Deck: Rise of the True Dragons", "structure-deck", SET_IMG("SR02"), "casual-anime", "C", tags)
    if "geargia rampage" in n:
        return ("sd-geargia-rampage", "Structure Deck: Geargia Rampage", "structure-deck", SET_IMG("SDGR"), "casual-anime", "C", tags)
    if "freezing chains" in n:
        return ("sd-freezing-chains", "Structure Deck: Freezing Chains (Ice Barrier)", "structure-deck", SET_IMG("SDFC"), "ice-barrier", "B", tags)
    if "cyberse link" in n:
        return ("sd-cyberse-link", "Structure Deck: Cyberse Link", "structure-deck", SET_IMG("SDCL"), "casual-anime", "C", tags)
    if "seto kaiba" in n and "structure" in n:
        return ("sd-seto-kaiba", "Structure Deck: Seto Kaiba (ABC)", "structure-deck", SET_IMG("SDKS"), "abc-kaiba", "C", tags)
    if "yugi muto" in n and "structure" in n:
        return ("sd-yugi-muto", "Structure Deck: Yugi Muto (Magnet Warrior)", "structure-deck", SET_IMG("SDMY"), "casual-anime", "C", tags)

    # --- GOD, CHRONICLES & STARTER DECKS ---
    if "spirit charmers" in n:
        return ("chronicles-spirit-charmers", "The Chronicles Deck: Spirit Charmers (All-Foil)", "starter-god", SET_IMG("SDCH"), "spirit-charmers", "C", tags)
    if "fallen & the virtuous" in n or "fallen and the virtuous" in n:
        return ("chronicles-fallen-virtuous", "The Chronicles Deck: The Fallen & The Virtuous (All-Foil)", "starter-god", SET_IMG("CH01"), "branded-albaz", "A", tags + ["All-Foil"])
    if "obelisk" in n:
        key = "god-obelisk-ger" if is_ger else "god-obelisk"
        title = "Egyptian God Deck: Obelisk the Tormentor (GER)" if is_ger else "Egyptian God Deck: Obelisk the Tormentor"
        return (key, title, "starter-god", SET_IMG("EGO1"), "egyptian-gods", "C", tags)
    if "slifer" in n:
        key = "god-slifer-ger" if is_ger else "god-slifer"
        title = "Egyptian God Deck: Slifer the Sky Dragon (GER)" if is_ger else "Egyptian God Deck: Slifer the Sky Dragon"
        return (key, title, "starter-god", SET_IMG("EGS1"), "egyptian-gods", "C", tags)
    if "2 player starter" in n or "2-player starter" in n:
        return ("starter-2-player", "2-Player Starter Set (Divine Arsenal AA-ZEUS)", "starter-god", CARD_IMG(90448279), "starter-learn", "K", tags)
    if "yuya & declan" in n or "yuya & declan" in n.replace("and", "&"):
        return ("starter-yuya-declan", "2-Player Starter Deck: Yuya & Declan", "starter-god", SET_IMG("YS15"), "starter-learn", "C", tags)
    if "starter deck yuya" in n:
        return ("starter-yuya", "Starter Deck: Yuya", "starter-god", SET_IMG("YS15"), "starter-learn", "C", tags)
    if "pegasus starter" in n:
        return ("starter-pegasus-esp", "Starter Deck: Pegasus (Spanish)", "starter-god", SET_IMG("SDP"), "casual-anime", "K", tags)
    if "joey starter" in n:
        return ("starter-joey-esp", "Starter Deck: Joey (Spanish)", "starter-god", SET_IMG("SDJ"), "casual-anime", "K", tags)
    if "twisted nightmares" in n:
        return ("sd-speed-duel-twisted", "Speed Duel Starter Decks: Twisted Nightmares", "starter-god", SET_IMG("SS05"), "casual-anime", "K", tags)
    if "midterm paradox" in n:
        key = "speed-duel-midterm-ger" if is_ger else "speed-duel-midterm"
        title = "Speed Duel GX: Midterm Paradox Mini Box (GER)" if is_ger else "Speed Duel GX: Midterm Paradox Mini Box"
        return (key, title, "starter-god", SET_IMG("SGX2"), "casual-anime", "K", tags)
    if "duelists of shadow" in n:
        return ("speed-duel-duelists-shadows", "Speed Duel GX: Duelists of Shadows Box", "starter-god", SET_IMG("SGX3"), "casual-anime", "K", tags)
    if "streets of battle city" in n:
        return ("speed-duel-streets-bc", "Speed Duel: Streets of Battle City Box", "starter-god", SET_IMG("SBC1"), "casual-anime", "K", tags)
    if "speed duel gx" in n or "speed duel academy" in n:
        return ("speed-duel-gx-academy", "Speed Duel GX: Duel Academy Box", "starter-god", SET_IMG("SGX1"), "casual-anime", "K", tags)
    if "battle city finals" in n:
        return ("speed-duel-battle-city-finals", "Speed Duel: Battle City Finals Box", "starter-god", SET_IMG("SBCB"), "casual-anime", "K", tags)
    if "attack from the deep" in n:
        return ("speed-duel-attack-deep", "Speed Duel: Attack from the Deep Booster", "booster-pack", SET_IMG("SBAD"), None, "K", tags)
    if "scars of battle" in n:
        return ("speed-duel-scars", "Speed Duel: Scars of Battle Booster", "booster-pack", SET_IMG("SBSC"), None, "K", tags)
    if "trials of the kingdom" in n:
        return ("speed-duel-trials", "Speed Duel: Trials of the Kingdom Booster", "booster-pack", SET_IMG("SBTK"), None, "K", tags)

    # --- TINS & MEGA-PACK BUNDLES ---
    if "dueling heroes" in n:
        return ("tin-dueling-heroes", "25th Anniversary Tin: Dueling Heroes (2023)", "tin", SET_IMG("TN23"), "staple-reprints", "A", tags)
    if "dueling mirrors" in n:
        return ("tin-dueling-mirrors", "25th Anniversary Tin: Dueling Mirrors (2024)", "tin", SET_IMG("MP23"), "staple-reprints", "A", tags)
    if "pharaoh's gods" in n or "pharaohs gods" in n:
        return ("tin-2022-pharaoh", "2022 Tin of the Pharaoh's Gods", "tin", SET_IMG("MP22"), "staple-reprints", "B", tags)
    if "ancient battles" in n:
        return ("tin-2021-ancient", "2021 Tin of Ancient Battles", "tin", SET_IMG("MP21"), "staple-reprints", "B", tags)
    if "mega-pack bundle" in n or "mega pack bundle" in n:
        return ("bundle-2025-megapack", "2025 Mega-Pack Bundle", "tin", SET_IMG("MP25"), "staple-reprints", "A", tags)
    if ("mega pack tin 2025" in n or "mega-pack tin" in n or "mega tin 2025" in n):
        return ("tin-2025-megapack", "2025 Mega-Pack Tin", "tin", SET_IMG("MP25"), "staple-reprints", "A", tags)

    # --- LEGENDARY & SPECIAL BOXES ---
    if "legendary modern deck" in n:
        return ("box-legendary-modern-2026", "Legendary Modern Decks 2026 (Mitsurugi / Sky Striker / X-Saber)", "legendary-box", SET_IMG("L26D"), "mitsurugi", "S", tags)
    if "legendary arc-v" in n or "legendary arc v" in n:
        return ("box-legendary-arc-v", "Legendary Arc-V Decks (Lunalight / Odd-Eyes / Speedroid)", "legendary-box", SET_IMG("LAVD"), "lunalight", "B", tags)
    if "legendary 5d" in n or ("legendary decks ii" in n and "5d" in n):
        return ("box-legendary-5ds", "Legendary 5D's Decks", "legendary-box", SET_IMG("LC05"), "blackwing", "B", tags)
    if "legendary decks ii" in n:
        return ("box-legendary-decks-2", "Legendary Decks II Box Set (Yugi / Kaiba / Joey)", "legendary-box", SET_IMG("LDK2"), "casual-anime", "K", tags)
    if "yugi's legendary decks" in n or "yugis legendary decks" in n:
        return ("box-yugis-legendary-decks", "Yugi's Legendary Decks (King of Games)", "legendary-box", SET_IMG("YGLD"), "casual-anime", "K", tags)
    if "legendary collection: 25th" in n or "legendary collection 25th" in n:
        return ("box-lc-25th", "Legendary Collection: 25th Anniversary Edition", "legendary-box", SET_IMG("LC01"), "casual-anime", "K", tags)
    if "legendary collection kaiba" in n or "kaiba legendary collection" in n:
        return ("box-lc-kaiba", "Legendary Collection Kaiba", "legendary-box", SET_IMG("LC06"), "blue-eyes", "K", tags)
    if "magnificent mavens" in n:
        return ("box-magnificent-mavens", "Holiday Box 2022: Magnificent Mavens", "legendary-box", SET_IMG("MAMA"), "staple-reprints", "A", tags)
    if "hidden arsenal 5" in n:
        return ("box-hidden-arsenal-5", "Hidden Arsenal 5: Steelswarm Invasion Special Edition", "legendary-box", SET_IMG("HA05"), None, "K", tags)
    if "hidden arsenal" in n and "chapter 1" in n:
        return ("box-hidden-arsenal-ch1", "Hidden Arsenal: Chapter 1 Box", "legendary-box", SET_IMG("HAC1"), None, "K", tags)
    if "legendary duelists: season 3" in n:
        return ("box-lds3", "Legendary Duelists: Season 3 Box", "legendary-box", SET_IMG("LDS3"), None, "K", tags)
    if "ghosts from the past 2022" in n:
        return ("box-ghosts-past-2", "Ghosts From the Past: The 2nd Haunting (2022)", "legendary-box", SET_IMG("GFP2"), None, "K", tags)
    if "legendary dragon deck" in n or "dragon decks legendary" in n:
        return ("box-legendary-dragon", "Legendary Dragon Decks", "legendary-box", SET_IMG("LEDD"), "cyber-dragon", "K", tags)
    if "legendary hero deck" in n:
        return ("box-legendary-hero", "Legendary Hero Decks (Phantom Knights / HERO / Nordic)", "legendary-box", SET_IMG("LEHD"), "hero", "B", tags)
    if "magnificent monsters sealed case" in n:
        return ("case-magnificent-monsters", "Magnificent Monsters — Sealed Case", "legendary-box", SET_IMG("MAMO"), None, "K", tags)
    if "magnificent monsters" in n:
        return ("box-magnificent-monsters", "Magnificent Monsters Box", "legendary-box", SET_IMG("MAMO"), "staple-reprints", "A", tags)
    if "magnificent maestros" in n:
        return ("box-magnificent-maestros", "Magnificent Maestros Special Box", "legendary-box", SET_IMG("MAMS"), "staple-reprints", "A", tags)
    if "battles of legend" in n and "chapter 1" in n:
        return ("box-bol-chapter1", "Battles of Legend: Chapter 1 Box Set", "legendary-box", SET_IMG("BLC1"), "staple-reprints", "B", tags)
    if "ghosts from the past" in n:
        return ("box-ghosts-past", "Ghosts From the Past Display Box", "legendary-box", SET_IMG("GFTP"), None, "K", tags)
    if "maximum gold" in n:
        return ("box-max-gold-eldorado", "Maximum Gold: El Dorado Box", "legendary-box", SET_IMG("MGED"), "staple-reprints", "B", tags)
    if "ignition assault" in n:
        return ("box-ignition-assault-se", "Ignition Assault: Special Edition", "legendary-box", SET_IMG("IGAS"), None, "K", tags)
    if "special editioni/tuckboxovi" in n:
        return ("box-tuckbox-mix", "Special Edition / Tuckbox (razni setovi)", "legendary-box", SET_IMG("ALIN"), None, None, tags)

    # --- TUCKBOXES (3-PACK) ---
    if is_tuckbox:
        if "beyond the brave" in n:
            return ("tuckbox-beyond-the-brave", "Beyond the Brave 3-Pack Tuckbox", "legendary-box", SET_IMG("BETB"), "meta-2026", "A", tags + ["3-Pack"])
        if "alliance insight" in n:
            return ("tuckbox-alliance-insight", "Alliance Insight 3-Pack Tuckbox", "legendary-box", SET_IMG("ALIN"), "maliss-ryzeal", "S", tags + ["3-Pack"])
        if "phantom revenge" in n:
            return ("tuckbox-phantom-revenge", "Phantom Revenge 3-Pack Tuckbox", "legendary-box", SET_IMG("PHRE"), "meta-2026", "A", tags + ["3-Pack"])
        if "maze of muertos" in n:
            return ("tuckbox-maze-muertos", "Maze of Muertos 3-Pack Tuckbox", "legendary-box", SET_IMG("MZMU"), "meta-2026", "A", tags + ["3-Pack"])
        if "chaos origins" in n:
            return ("tuckbox-chaos-origins", "Chaos Origins 3-Pack Tuckbox", "legendary-box", SET_IMG("CORI"), "meta-2026", "S", tags + ["3-Pack"])
        if "blazing dominion" in n:
            return ("tuckbox-blazing-dominion", "Blazing Dominion 3-Pack Tuckbox", "legendary-box", SET_IMG("BLZD"), "meta-2026", "S", tags + ["3-Pack"])
        if "rarity collection v" in n or "rarity collection 5" in n:
            return ("tuckbox-rarity-5", "Rarity Collection V 3-Pack Tuckbox", "legendary-box", SET_IMG("RA05"), "staple-reprints", "S", tags + ["3-Pack"])
        if "quarter century stampede" in n:
            return ("tuckbox-qc-stampede", "Quarter Century Stampede Tuckbox", "legendary-box", SET_IMG("RA04"), "staple-reprints", "S", tags + ["3-Pack"])
        if "light of destruction" in n:
            return ("tuckbox-lodt", "Light of Destruction (Reprint) 3-Pack Tuckbox", "legendary-box", SET_IMG("LODT"), "lightsworn", "K", tags + ["3-Pack"])

    # --- BOOSTER SETS (PACK vs DISPLAY 24) ---
    booster_sets = [
        ("crossover breakers", "crossover-breakers", "Crossover Breakers", SET_IMG("CRBR"), "maliss-ryzeal", "S"),
        ("justice hunters", "justice-hunters", "Justice Hunters", SET_IMG("JUSH"), "justice-hunters", "S"),
        ("alliance insight", "alliance-insight", "Alliance Insight", SET_IMG("ALIN"), "maliss-ryzeal", "S"),
        ("rarity collection v", "rarity-collection-5", "Rarity Collection V (25th Anniv)", SET_IMG("RA05"), "staple-reprints", "S"),
        ("rarity collection 5", "rarity-collection-5", "Rarity Collection V (25th Anniv)", SET_IMG("RA05"), "staple-reprints", "S"),
        ("rarity collection ii", "rarity-collection-2", "25th Anniversary Rarity Collection II", SET_IMG("RA02"), "staple-reprints", "S"),
        ("rarity collection", "rarity-collection-1", "25th Anniversary Rarity Collection", SET_IMG("RA01"), "staple-reprints", "S"),
        ("blazing dominion", "blazing-dominion", "Blazing Dominion", SET_IMG("BLZD"), "meta-2026", "S"),
        ("chaos origins", "chaos-origins", "Chaos Origins", SET_IMG("CORI"), "meta-2026", "S"),
        ("beyond the brave", "beyond-the-brave", "Beyond the Brave", SET_IMG("BETB"), "meta-2026", "A"),
        ("glorious victors", "glorious-victors", "Glorious Victors", SET_IMG("GLVI"), "meta-2026", "A"),
        ("pride and soul", "pride-and-soul", "Pride and Soul", CARD_IMG(46986414), "meta-2026", "A"),
        ("immortal phoenix", "immortal-phoenix", "Immortal Phoenix", SET_IMG("IMPH"), "meta-2026", "A"),
        ("maze of the machines", "maze-of-the-machines", "Maze of the Machines", CARD_IMG(10443957), "meta-2026", "A"),
        ("circuit break", "circuit-break", "Circuit Break", SET_IMG("CIBR"), None, "K"),
        ("quarter century stampede", "qc-stampede", "Quarter Century Stampede", SET_IMG("RA04"), "staple-reprints", "S"),
        ("quarter century bonanza", "qc-bonanza", "Quarter Century Bonanza", SET_IMG("RA04"), "staple-reprints", "S"),
        ("supreme darkness", "supreme-darkness", "Supreme Darkness", SET_IMG("SUDA"), "meta-2026", "A"),
        ("the infinite forbidden", "infinite-forbidden", "The Infinite Forbidden", SET_IMG("INFO"), "staple-reprints", "A"),
        ("phantom nightmare", "phantom-nightmare", "Phantom Nightmare", SET_IMG("PHNI"), "fire-kings", "A"),
        ("age of overlord", "age-of-overlord", "Age of Overlord", SET_IMG("AGOV"), "staple-reprints", "A"),
        ("darkwing blast", "darkwing-blast", "Darkwing Blast", SET_IMG("DABL"), "staple-reprints", "A"),
        ("photon hypernova", "photon-hypernova", "Photon Hypernova", SET_IMG("PHHY"), None, "B"),
        ("maze of memories", "maze-of-memories", "Maze of Memories", SET_IMG("MAZE"), None, "B"),
        ("maze of millennia", "maze-of-millennia", "Maze of Millennia", SET_IMG("MZMI"), None, "B"),
        ("crystal revenge", "bol-crystal-revenge", "Battles of Legend: Crystal Revenge", SET_IMG("BLCR"), None, "B"),
        ("monstrous revenge", "bol-monstrous-revenge", "Battles of Legend: Monstrous Revenge", SET_IMG("BLMR"), "staple-reprints", "A"),
        ("terminal revenge", "bol-terminal-revenge", "Battles of Legend: Terminal Revenge", SET_IMG("BLTR"), "staple-reprints", "A"),
        ("world championship 2025", "wc-2025-limited", "World Championship 2025 Limited Pack", SET_IMG("25LP"), None, "K"),
        ("legend of blue eyes", "retro-lob-25th", "Legend of Blue Eyes White Dragon (25th Reprint)", SET_IMG("LOB"), None, "K"),
        ("dark crisis", "retro-dcr-25th", "Dark Crisis (25th Reprint)", SET_IMG("DCR"), None, "K"),
        ("invasion of chaos", "retro-ioc-25th", "Invasion of Chaos (25th Reprint)", SET_IMG("IOC"), None, "K"),
        ("spell ruler", "retro-srl-25th", "Spell Ruler (25th Reprint)", SET_IMG("SRL"), None, "K"),
        ("metal raiders", "retro-mrd-25th", "Metal Raiders (25th Reprint)", SET_IMG("MRD"), None, "K"),
        ("pharaoh's servant", "retro-psv-25th", "Pharaoh's Servant (25th Reprint)", SET_IMG("PSV"), None, "K"),
        ("duelist's advance", "duelists-advance", "Duelist's Advance", SET_IMG("DUAD"), "meta-2026", "A"),
        ("duelist advance", "duelists-advance", "Duelist's Advance", SET_IMG("DUAD"), "meta-2026", "A"),
        ("doom of dimensions", "doom-of-dimensions", "Doom of Dimensions", SET_IMG("DOOD"), "meta-2026", "A"),
        ("phantom revenge", "phantom-revenge", "Phantom Revenge", SET_IMG("PHRE"), "meta-2026", "A"),
        ("burst protocol", "burst-protocol", "Burst Protocol", SET_IMG("BPRO"), "meta-2026", "A"),
        ("rage of the abyss", "rage-of-the-abyss", "Rage of the Abyss", SET_IMG("ROTA"), "staple-reprints", "A"),
        ("legacy of destruction", "legacy-of-destruction", "Legacy of Destruction", SET_IMG("LEDE"), "staple-reprints", "A"),
        ("maze of muertos", "maze-of-muertos", "Maze of Muertos", SET_IMG("MZMU"), "meta-2026", "A"),
        ("maze of the muertos", "maze-of-muertos", "Maze of Muertos", SET_IMG("MZMU"), "meta-2026", "A"),
        ("maze of the master", "maze-of-the-master", "Maze of the Master", SET_IMG("MZTM"), "meta-2026", "A"),
        ("glorious gallery", "bol-glorious-gallery", "Battles of Legend: Glorious Gallery", SET_IMG("BLGG"), "staple-reprints", "A"),
        ("monster mayhem", "bol-monster-mayhem", "Battles of Legend: Monster Mayhem", SET_IMG("BLMM"), "staple-reprints", "A"),
        ("world championship 2026", "wc-2026-limited", "World Championship 2026 Limited Pack", SET_IMG("25LP"), None, "K"),
        ("duelist nexus", "duelist-nexus", "Duelist Nexus", SET_IMG("DUNE"), "crimson-king", "B"),
        ("cyberstorm access", "cyberstorm-access", "Cyberstorm Access", SET_IMG("CYAC"), "staple-reprints", "B"),
        ("wild survivors", "wild-survivors", "Wild Survivors", SET_IMG("WISU"), "meta-2026", "B"),
        ("valiant smashers", "valiant-smashers", "Valiant Smashers", SET_IMG("VASM"), None, "B"),
        ("tactical masters", "tactical-masters", "Tactical Masters", SET_IMG("TAMA"), None, "B"),
        ("amazing defenders", "amazing-defenders", "Amazing Defenders", SET_IMG("AMDE"), None, "B"),
        ("dimension force", "dimension-force", "Dimension Force", SET_IMG("DIFO"), None, "B"),
        ("dawn of majesty", "dawn-of-majesty", "Dawn of Majesty", SET_IMG("DAMA"), None, "C"),
        ("lightning overdrive", "lightning-overdrive", "Lightning Overdrive", SET_IMG("LIOV"), None, "C"),
        ("blazing vortex", "blazing-vortex", "Blazing Vortex", SET_IMG("BLVO"), None, "C"),
        ("ancient guardians", "ancient-guardians", "Ancient Guardians", SET_IMG("ANGU"), None, "C"),
        ("soulburning volcano", "soulburning-volcano", "Legendary Duelists: Soulburning Volcano", SET_IMG("LD10"), "volcanic", "C"),
        ("synchro storm", "synchro-storm", "Legendary Duelists: Synchro Storm", SET_IMG("LED8"), "speedroid", "B"),
        ("duels from the deep", "duels-from-deep", "Legendary Duelists: Duels From the Deep", SET_IMG("LED9"), None, "C"),
        ("brothers of legend", "brothers-of-legend", "Brothers of Legend", SET_IMG("BROL"), "staple-reprints", "B"),
        ("light of destruction", "light-of-destruction", "Light of Destruction (Reprint)", SET_IMG("LODT"), "lightsworn", "K"),
        ("retro pack 2", "retro-pack-2", "Retro Pack 2", SET_IMG("RP02"), None, "K"),
        ("star pack arc-v", "star-pack-arc-v", "Star Pack ARC-V", SET_IMG("SP15"), None, "C"),
        ("star pack vrains", "star-pack-vrains", "Star Pack VRAINS", SET_IMG("SP15"), None, "C"),
        ("ots 29", "ots-29", "OTS Tournament Pack 29", SET_IMG("OP29"), "staple-reprints", "A"),
    ]

    for kw, slug, title, img, mid, tier in booster_sets:
        if kw in n:
            if is_box24:
                key = f"box24-{slug}-ger" if is_ger else f"box24-{slug}"
                t = f"{title} — Booster Box (24)" + (" [GER]" if is_ger else "")
                return (key, t, "booster-box", img, mid, tier, tags + ["24 Pack"])
            else:
                key = f"pack-{slug}-ger" if is_ger else f"pack-{slug}"
                t = f"{title} — Booster Pack" + (" [GER]" if is_ger else "")
                return (key, t, "booster-pack", img, mid, tier, tags)

    # Fallback
    slug = re.sub(r"[^a-z0-9]+", "-", n).strip("-")
    return (slug, raw_name, "legendary-box", CARD_IMG(89631139), None, None, tags)


META_TIERS = [
    {
        "id": "maliss-ryzeal",
        "name": "M∀LICE (Maliss) & Ryzeal",
        "tier": "S",
        "power": 9.8,
        "difficulty": "Srednja–Visoka",
        "playstyle": "Link Cyberse / Rank 4 Xyz Combo",
        "image": CARD_IMG(34909328),
        "secondaryImage": CARD_IMG(20726052),
        "copiesNeeded": "Booster Box / Singlovi (Crossover Breakers + Alliance Insight)",
        "summary": "Apsolutni vrh TCG mete. Maliss koristi banishment i Cyberse linkove sa ogromnom otpornošću na handtrapove, dok je Ryzeal najkonzistentniji Rank 4 Xyz motor u igri (Ryzeal Detonator).",
        "strengths": ["Ekstremna konzistentnost (1-card kombo)", "Igra kroz više handtrapova", "Ogromna prisutnost na YCS/Regional turnirima"],
        "weaknesses": ["Skuplji za kompletiranje preko singlova", "Često na meti banliste"],
        "keyCards": ["Ryzeal Detonator", "Ext Ryzeal", "Maliss <Q> White Binder", "Maliss <P> Dormouse"],
        "relatedKeys": ["pack-crossover-breakers", "box24-crossover-breakers", "pack-alliance-insight", "box24-alliance-insight", "tuckbox-alliance-insight"]
    },
    {
        "id": "justice-hunters",
        "name": "Dracotail / K9 / Yummy",
        "tier": "S",
        "power": 9.5,
        "difficulty": "Srednja",
        "playstyle": "Fusion / Rank 5 Xyz / Synchro Tempo",
        "image": CARD_IMG(33760966),
        "copiesNeeded": "Booster Box / Singlovi (Justice Hunters)",
        "summary": "Tri najjača nova arhetipa iz Justice Hunters seta koji definišu 2026 TCG turnire. Dracotail spaja Fusion i Spellcaster/Dragon prednost, K9 prekida protivnika na njegovom potezu, a Yummy nudi eksplozivan Synchro plafon.",
        "strengths": ["Moderni 2026 dizajn bez mrtvih karata", "Odličan grind game i interakcija na turn 0", "Visoka vrednost karata iz seta"],
        "weaknesses": ["Zahteva učenje novih linija", "Visoka potražnja za ključnim Ultra/Secret kartama"],
        "keyCards": ["Dracotail Arthalion", "K9-04 Noroi", "Yummy★Snatchy"],
        "relatedKeys": ["pack-justice-hunters", "box24-justice-hunters"]
    },
    {
        "id": "mitsurugi",
        "name": "Mitsurugi (Reptile Ritual)",
        "tier": "S",
        "power": 9.3,
        "difficulty": "Srednja",
        "playstyle": "Ritual Midrange / Tribute Disruption",
        "image": CARD_IMG(19899073),
        "copiesNeeded": "1x Legendary Modern Decks 2026 ili 1x Mitsurugi Deck Pack (~1.050–3.229 RSD)",
        "summary": "Najbolji odnos cene i snage u 2026! TCG-ekskluzivni Reptile Ritual arhetip koji čisti protivničku tablu preko Ame no Murakumo no Mitsurugi i savršeno se kombinuje sa Ryzeal ili čistim Ritual motorom.",
        "strengths": ["Dostupan direktno u Legendary Modern Decks 2026", "Masivan board wipe + beskonačni resursi", "Jedan od najjačih motora za turnire"],
        "weaknesses": ["Osetljiv na Droll & Lock Bird i Banish floodgateove"],
        "keyCards": ["Ame no Murakumo no Mitsurugi", "Mitsurugi Ritual", "Mitsurugi Prayers"],
        "relatedKeys": ["box-legendary-modern-2026", "lmd-mitsurugi", "custom-mitsurugi"]
    },
    {
        "id": "blue-eyes",
        "name": "Blue-Eyes White Destiny",
        "tier": "S",
        "power": 9.1,
        "difficulty": "Laka–Srednja",
        "playstyle": "Synchro Control / Midrange Dragon",
        "image": SET_IMG("SDWD"),
        "copiesNeeded": "3x Structure Deck (~3.600–4.023 RSD)",
        "summary": "NAJBOLJI STRUCTURE DECK ZA KUPOVINU U SRBIJI! Novi talas podrške (Maiden of White, Wishes for Eyes of Blue, Blue-Eyes Spirit Ultimate Dragon) + top staples u samoj kutiji (Ash Blossom, Infinite Impermanence, Effect Veiler, Nibiru)!",
        "strengths": ["3x kutije daju skoro kompletan turnirski špil", "Sadrži Ash Blossom, Imperm, Veiler, Nibiru!", "Sa Primite motorom lako ulazi u Top Cut na regionalima"],
        "weaknesses": ["Ponekad povuče 'brick' (Blue-Eyes White Dragon u ruci)", "Bystial karte znaju da zasmetaju"],
        "keyCards": ["Blue-Eyes Ultimate Spirit Dragon", "Wishes for Eyes of Blue", "Maiden of White", "Ash Blossom", "Infinite Impermanence"],
        "relatedKeys": ["sd-blue-eyes-white-destiny", "box-lc-kaiba"]
    },
    {
        "id": "fire-kings",
        "name": "Fire Kings",
        "tier": "A",
        "power": 8.6,
        "difficulty": "Srednja",
        "playstyle": "Destruction Midrange / Graveyard Loop",
        "image": SET_IMG("SR14"),
        "copiesNeeded": "3x Structure Deck (~3.753 RSD na gnom.rs)",
        "summary": "Izuzetno otporan midrange špil koji pretvara uništavanje svojih karata u prednost. 3x Structure Decka odmah daje Infinite Impermanence, Droll & Lock Bird i jak Fire King motor koji dominira na lokalima.",
        "strengths": ["Neverovatan grind game i board wipe (Garunix Eternity)", "Odlični reprinti (Imperm, Droll, Solemn Judgment)", "Lako se nadograđuje (Ulcanix / Tri-Brigade / Snake-Eye)"],
        "weaknesses": ["Slab na graveyard hate (Shifter, Macro Cosmos)", "Bez Ulcanix-a nešto sporiji start"],
        "keyCards": ["Sacred Fire King Garunix", "Legendary Fire King Ponix", "Garunix Eternity", "Infinite Impermanence"],
        "relatedKeys": ["sd-fire-kings"]
    },
    {
        "id": "sky-striker",
        "name": "Sky Striker",
        "tier": "A",
        "power": 8.5,
        "difficulty": "Visoka",
        "playstyle": "Spell Control / Going Second Toolbox",
        "image": CARD_IMG(26077387),
        "copiesNeeded": "1x Legendary Modern Decks 2026 ili Sky Striker Pack (~1.250–3.229 RSD)",
        "summary": "Kultni control špil koji u rukama dobrog igrača i dalje uzima YCS i regionalne topove. Izuzetno nagrađuje znanje protivničkih špilova, a u Legendary Modern Decks 2026 dolazi spreman za igru.",
        "strengths": ["Ogromna fleksibilnost i board breaker potencijal", "Izuzetno zabavan i tehnički zahtevan", "Veoma jeftin ulaz kroz LMD 2026"],
        "weaknesses": ["Visok skill ceiling — greške se skupo plaćaju", "Anti-Spell Fragrance i Spell negate table su težak matchup"],
        "keyCards": ["Sky Striker Ace - Raye", "Sky Striker Mobilize - Engage!", "Widow Anchor", "S.P.E.C.T.R.A. / Kagari"],
        "relatedKeys": ["lmd-sky-striker", "box-legendary-modern-2026"]
    },
    {
        "id": "branded-albaz",
        "name": "Branded (Albaz Strike)",
        "tier": "A",
        "power": 8.4,
        "difficulty": "Visoka",
        "playstyle": "Fusion Midrange / Resource Engine",
        "image": SET_IMG("SDAZ"),
        "copiesNeeded": "3x Albaz Strike (~5.670 RSD) + par jeftinih Despia/Bystial singlova",
        "summary": "Jedan od najvoljenijih i najdubljih Fusion špilova svih vremena. Iako je Branded Fusion ograničen ili česta meta Ash Blossoma, ogroman card pool i fleksibilnost čine ga večnim A-tier / High-Rogue favoritom.",
        "strengths": ["Mirrorjade je i dalje jedan od najboljih boss monstera", "Neverovatna dubina komboa i oporavka", "Super Po-ly & Pot of Extravagance u kutiji"],
        "weaknesses": ["Ash Blossom na Branded Fusion boli", "Traži dodatne singlove (Aluber, Granguignol, Quem) za punu snagu"],
        "keyCards": ["Mirrorjade the Iceblade Dragon", "Branded Fusion", "Fallen of Albaz", "Lubellion"],
        "relatedKeys": ["sd-albaz-strike"]
    },
    {
        "id": "staple-reprints",
        "name": "Staple & Meta Reprint Setovi (Rarity / Tinovi)",
        "tier": "A",
        "power": 8.8,
        "difficulty": "Za sve igrače",
        "playstyle": "Handtrapovi, Board Breakeri & Extra Deck Staples",
        "image": SET_IMG("RA05"),
        "copiesNeeded": "Boosteri / Tuckbox / Mega-Pack Tin",
        "summary": "Nije jedan deck, već najvažniji izvor turnirskih karata (Mulcharmy, Ash, Imperm, S:P Little Knight, Ty-Phon, Triple Tactics, Nibiru). Rarity Collection II / V i Mega-Pack Tinovi su najbolji izbor ako otvaraš pakove.",
        "strengths": ["Svaki pack ima garantovane foil / luxury rare karte", "Najlakši način za nabavku skupih handtrapova", "Velika vrednost za trejdovanje"],
        "weaknesses": ["Otvaranje boostera je uvek sreća u odnosu na Structure Deckove"],
        "keyCards": ["S:P Little Knight", "Ash Blossom", "Mulcharmy Fuwalos", "Forbidden Droplet", "Nibiru"],
        "relatedKeys": ["pack-rarity-collection-5", "box24-rarity-collection-5", "tuckbox-rarity-5", "tuckbox-qc-stampede", "pack-rarity-collection-2", "tin-2025-megapack", "bundle-2025-megapack", "tin-dueling-heroes", "tin-dueling-mirrors", "box-magnificent-monsters", "box-magnificent-maestros"]
    },
    {
        "id": "crimson-king",
        "name": "Crimson King (Red Dragon Archfiend)",
        "tier": "B",
        "power": 7.6,
        "difficulty": "Laka",
        "playstyle": "Synchro Combo / Big Boss Dragons",
        "image": SET_IMG("SDCK"),
        "copiesNeeded": "3x Structure Deck (~4.197 RSD na games.rs / 2.970 RSD GER na ananas)",
        "summary": "Omiljeni Jack Atlas Synchro špil! Jako lak za učenje, izbacuje ogromne zmajeve (Red Supernova Dragon, Hot Red Dragon Archfiend Abyss) i odličan je izbor za početak ili lokalne turnire.",
        "strengths": ["Super jednostavan i zabavan Synchro kombo", "Jeftin 3x ulaz + solidni reprinti", "Odličan na lokalima (može se spojiti sa Centur-Ion / Bystial)"],
        "weaknesses": ["Nibiru ili Imperm na Red Rising Dragon ume da zaustavi potez", "Linearna linija igranja"],
        "keyCards": ["Soul Resonator", "Crimson Gaia", "Red Supernova Dragon", "Scarred Dragon Archfiend"],
        "relatedKeys": ["sd-crimson-king", "sd-crimson-king-ger"]
    },
    {
        "id": "traptrix",
        "name": "Beware of Traptrix",
        "tier": "B",
        "power": 7.5,
        "difficulty": "Laka–Srednja",
        "playstyle": "Trap Control / Rank 4 Xyz",
        "image": SET_IMG("SDBT"),
        "copiesNeeded": "3x Structure Deck (~6.453 RSD)",
        "summary": "Fantastičan control špil direktno iz 3 kutije! Sadrži Ash Blossom, Evenly Matched, Harpie's Feather Duster i Raigeki — jedan od najkompletnijih 'out-of-the-box' Structure Deckova ikada.",
        "strengths": ["Radi 100% kompletno samo iz 3 kutije bez dodatnih kupovina", "Brutalni staples: Ash Blossom + Evenly Matched", "Dominira kad ide prvi (Going 1st)"],
        "weaknesses": ["Teško igra Going 2nd protiv jakih meta tabli", "Nešto skuplji Structure Deck u Srbiji"],
        "keyCards": ["Traptrix Sera", "Traptrix Pudica", "Traptrix Holeutea", "Evenly Matched", "Ash Blossom"],
        "relatedKeys": ["sd-beware-of-traptrix"]
    },
    {
        "id": "dark-world",
        "name": "Dark World",
        "tier": "B",
        "power": 7.4,
        "difficulty": "Srednja–Visoka",
        "playstyle": "Discard Combo / Hand Rip",
        "image": SET_IMG("SR13"),
        "copiesNeeded": "3x Structure Deck (~3.000–3.483 RSD)",
        "summary": "Eksplozivan combo špil koji vuče pola špila u jednom potezu i izbacuje Grapha Fusion + Link/Xyz negacije. Veoma jeftin na KP i gnom.rs!",
        "strengths": ["Jedan od najjeftinijih jakih Structure Deckova (od 1.000 RSD/kom)", "Ogroman plafon kad krene kombo (Skill Drain / Hand-loop)", "Nema 'once per turn' ograničenja na starim kartama"],
        "weaknesses": ["Droll & Lock Bird i Dimension Shifter ga potpuno gase", "Rizik od nasumičnog discard-a (Danger! karte pomažu)"],
        "keyCards": ["Grapha, Dragon Overlord of Dark World", "Genta, Gateman of Dark World", "Reign-Beaux"],
        "relatedKeys": ["sd-dark-world"]
    },
    {
        "id": "lightsworn",
        "name": "Lightsworn (Realm of Light)",
        "tier": "B",
        "power": 7.2,
        "difficulty": "Srednja",
        "playstyle": "Mill / Graveyard Chaos Synchro",
        "image": SET_IMG("SDLI"),
        "copiesNeeded": "3x Structure Deck (~2.709 RSD na gnom.rs!) + novija LEDE podrška",
        "summary": "Najjeftiniji Structure Deck u Srbiji (903 RSD na gnom.rs!). Sam po sebi je stariji klasik, ali uz par jeftinih Lightsworn karata iz Legacy of Destruction postaje ozbiljan Chaos/Synchro mill špil.",
        "strengths": ["Apsolutno najjeftiniji Structure Deck (903 RSD)", "Uz Dragonling & Weiss iz LEDE pravi lude table", "Klasik za ljubitelje Graveyard/Chaos strategija"],
        "weaknesses": ["Čist 3x Structure bez novijih singlova je spor (C-tier)", "Osetljiv na graveyard hate"],
        "keyCards": ["Judgment Dragon", "Raiden", "Charge of the Light Brigade", "Minerva"],
        "relatedKeys": ["sd-realm-of-light", "pack-light-of-destruction", "box24-light-of-destruction", "tuckbox-lodt"]
    },
    {
        "id": "cyber-dragon",
        "name": "Cyber Dragon / Cyberdark (Cyber Strike)",
        "tier": "B",
        "power": 7.1,
        "difficulty": "Laka",
        "playstyle": "Going Second OTK Machine",
        "image": SET_IMG("SDCS"),
        "copiesNeeded": "3x Cyber Strike (~3.600 RSD) ili Plixter Custom Deck (2.900 RSD)",
        "summary": "Kultni Going 2nd OTK špil koji guta protivničke mašine (Chimeratech Fortress/Megafleet) i dolazi sa Infinite Impermanence u svakoj Cyber Strike kutiji!",
        "strengths": ["Infinite Impermanence u svakom Structure Decku", "Zabavan i brz OTK (Cyber Dragon Infinity + Rampage)", "Lako se uči"],
        "weaknesses": ["Slabiji Going 1st", "Često gubi od modernih multi-negate tabli"],
        "keyCards": ["Cyber Dragon Infinity", "Cyberdark End Dragon", "Cyber Emergency", "Infinite Impermanence"],
        "relatedKeys": ["sd-cyber-strike", "custom-cyber-dragon", "box-legendary-dragon"]
    },
    {
        "id": "hero",
        "name": "Elemental / Destiny HERO",
        "tier": "B",
        "power": 7.3,
        "difficulty": "Srednja",
        "playstyle": "Fusion Combo / Floodgate Boss (Dark Law + Plasma)",
        "image": CARD_IMG(89943723),
        "copiesNeeded": "Custom Deck (Plixter 5.900 RSD) ili Legendary Hero Decks",
        "summary": "Večni fan-favorite sa ogromnom bazom podrške! Masked HERO Dark Law + Destiny HERO Plasma + DPE mogu da pobede bilo koji špil na lokalima.",
        "strengths": ["Dark Law i Plasma gase pola meta špilova", "Ogroman OTK potencijal", "Konami stalno izbacuje novu podršku"],
        "weaknesses": ["Čuveno slab na Nibiru (nema lako dostupan Omni-Negate)", "Skup za potpuno optimizovanje"],
        "keyCards": ["Masked HERO Dark Law", "Destiny HERO - Destroyer Phoenix Enforcer", "Elemental HERO Stratos"],
        "relatedKeys": ["custom-hero", "box-legendary-hero"]
    },
    {
        "id": "lunalight",
        "name": "Lunalight / Speedroid / Blackwing (Legendary Boxovi)",
        "tier": "B",
        "power": 7.0,
        "difficulty": "Srednja",
        "playstyle": "OTK Fusion / Wind Synchro / Dark Synchro",
        "image": SET_IMG("LAVD"),
        "copiesNeeded": "1x Legendary Arc-V (od 2.900 RSD) ili pojedinačni deck (900 RSD na heaventcg)",
        "summary": "Odlični budžet Rogue špilovi iz Legendary Arc-V i Legendary 5D's kutija. Za samo 900 RSD po špilu (ili 2.900–3.229 RSD za sva 3!) dobijaš spremne, brze i zabavne turnirske/lokal strategije.",
        "strengths": ["Smešno jeftin ulaz (900 RSD za ceo Lunalight ili Speedroid špil)", "Lunalight ima brutalan OTK, Speedroid ima jak Synchro plafon", "Blackwing je solidan budžet burn/synchro deck"],
        "weaknesses": ["Traže Extra Deck dopune za ozbiljnije turnire", "Osetljivi na prekide u ključnom choke-pointu"],
        "keyCards": ["Lunalight Leo Dancer", "Clear Wing Synchro Dragon", "Black-Winged Assault Dragon"],
        "relatedKeys": ["box-legendary-arc-v", "lavd-lunalight", "lavd-speedroid", "l5dd-crow", "box-legendary-5ds", "pack-synchro-storm", "box24-synchro-storm"]
    },
    {
        "id": "exosister",
        "name": "Exosister / Shaddoll / Ice Barrier / Volcanic / Ancient Gear / D/D/D",
        "tier": "B",
        "power": 7.1,
        "difficulty": "Srednja",
        "playstyle": "Anti-GY Xyz / Fusion / Synchro Floodgate / OTK",
        "image": CARD_IMG(42741437),
        "copiesNeeded": "Structure Deck / KP Custom Deck (1.000–3.300 RSD)",
        "summary": "Jaka grupa Rogue špilova dostupnih na našem tržištu. Exosister kažnjava graveyard špilove, Ice Barrier (Freezing Chains + nova podrška) je ozbiljan Synchro lock, D/D/D je za 'spreadsheet' genijalce, a Ancient Gear razbija table u jednom udarcu.",
        "strengths": ["Odličan 'surprise factor' na lokalima", "Niski troškovi ulaska preko KP oglasa i Structure Deckova", "Svaki ima jedinstven stil igre"],
        "weaknesses": ["Nisu konzistentni kao S/A tier meta špilovi"],
        "keyCards": ["Exosister Magnifica", "El Shaddoll Winda", "Lancea / Trishula", "Chaos Ancient Gear Giant"],
        "relatedKeys": ["custom-exosister", "sd-shaddoll-showdown", "sd-freezing-chains", "custom-volcanic", "custom-ancient-gear", "sd-pendulum-domination"]
    },
    {
        "id": "spirit-charmers",
        "name": "Spirit Charmers (The Chronicles Deck All-Foil)",
        "tier": "C",
        "power": 5.8,
        "difficulty": "Laka",
        "playstyle": "Spellcaster Beatdown / Kolekcionarski All-Foil",
        "image": SET_IMG("SDCH"),
        "copiesNeeded": "1x za kolekciju / 3x za casual (~1.200 RSD/kom na yugocards -50%!)",
        "summary": "NAJBOLJI POPUST U CENOVNIKU (1.200 RSD na yugocards.rs, -50%)! Ceo špil je All-Foil sa prelepim artworkom, ali je po snazi Casual / Fun kategorija — savršen za kolekcionare, poklon ili opuštenu igru sa društvom.",
        "strengths": ["Svaka karta je Foil (prelep za kolekciju)", "Sadrži solidne generic karte i Charmer Linkove", "Trenutno na ogromnom popustu (-50%)"],
        "weaknesses": ["Nema snagu za kompetitivnu metu", "Spor tempo"],
        "keyCards": ["Awakening of the Possessed", "Hiita / Wynn / Aussa / Eria Linkovi", "Dark Ruler No More"],
        "relatedKeys": ["chronicles-spirit-charmers", "custom-charmer"]
    },
    {
        "id": "crystal-beasts",
        "name": "Crystal Beasts / Monarchs / Machina / Odd-Eyes / X-Saber / Red-Eyes",
        "tier": "C",
        "power": 5.9,
        "difficulty": "Laka–Srednja",
        "playstyle": "Casual / Nostalgija / Budžet Fun",
        "image": SET_IMG("SDCB"),
        "copiesNeeded": "1x–3x Structure Deck (1.000–2.500 RSD)",
        "summary": "Zabavni i nostalgični špilovi. Crystal Beasts ima Ash Blossom & Dimension Shifter reprinte u Structure Decku (odlična vrednost za 1.000-1.341 RSD!), dok su Monarchs, Machina, Red-Eyes i Odd-Eyes odlični za casual duele.",
        "strengths": ["Crystal Beasts SD daje Ash Blossom + Shifter + Ghost Belle!", "Super za nostalgičnu i casual igru sa prijateljima", "Povoljna cena"],
        "weaknesses": ["Sporiji i manje otporni na moderne handtrapove"],
        "keyCards": ["Rainbow Dragon", "Ash Blossom (u Crystal Beasts SD)", "Erebus", "Red-Eyes Dark Dragoon"],
        "relatedKeys": ["sd-crystal-beasts", "custom-crystal-beast", "sd-emperor-of-darkness", "sd-mechanized-madness", "sd-master-of-pendulum", "lavd-odd-eyes", "custom-red-eyes", "custom-xsaber", "sd-synchron-extreme", "sd-seto-kaiba"]
    },
    {
        "id": "egyptian-gods",
        "name": "Egyptian God Decks (Slifer & Obelisk) & Anime Klasici",
        "tier": "C",
        "power": 4.8,
        "difficulty": "Vrlo Laka",
        "playstyle": "Nostalgija / Početnički / Casual",
        "image": SET_IMG("EGS1"),
        "copiesNeeded": "1x kutija (500 RSD GER ili 1.000–1.192 RSD EN)",
        "summary": "Čista nostalgija iz originalnog animea! Slifer i Obelisk su super za igranje sa drugarom za stolom ili kao poklon (i sadrže Harpie's Feather Duster!), ali nisu za turnire.",
        "strengths": ["Ikonične karte (Slifer / Obelisk) + Harpie's Feather Duster", "Veoma jeftini (od 500 RSD za GER / 1.000 RSD za EN)", "Idealni za učenje i casual igru"],
        "weaknesses": ["Nisu kompetitivni za turnire"],
        "keyCards": ["Slifer the Sky Dragon", "Obelisk the Tormentor", "Harpie's Feather Duster"],
        "relatedKeys": ["god-slifer", "god-obelisk", "god-slifer-ger", "god-obelisk-ger", "sd-yugi-muto", "sd-geargia-rampage", "sd-rise-of-true-dragons", "sd-cyberse-link", "custom-frightfur", "custom-fossil", "custom-ghostrick", "custom-archfiend", "custom-arcana-force", "custom-alexis", "custom-cloudian", "custom-vehicroid", "custom-ojama-armed"]
    },
    {
        "id": "casual-anime",
        "name": "Kolekcionarski & Starter Setovi (Speed Duel / Retro / Legendary II)",
        "tier": "K",
        "power": 5.0,
        "difficulty": "Početnički / Kolekcionarski",
        "playstyle": "Kolekcija, Učenje Igre, Speed Duel Format",
        "image": SET_IMG("LDK2"),
        "copiesNeeded": "1x Box Set",
        "summary": "Proizvodi namenjeni kolekcionarima, nostalgiji ili učenju pravila od nule (2-Player Starter Set sa AA-ZEUS-om, Speed Duel GX/Battle City, Retro Pack 2, Legendary Decks II, Kaiba Collection).",
        "strengths": ["Visoka kolekcionarska vrednost (raste vremenom)", "Speed Duel Box sadrži 8 gotovih špilova za društvo", "2-Player Starter Set je najbolji za učenje pravila"],
        "weaknesses": ["Nije namenjeno za standardni TCG turnirski format"],
        "keyCards": ["Divine Arsenal AA-ZEUS (u 2-Player Starter)", "Exodia / Blue-Eyes / Dark Magician (LDK2)"],
        "relatedKeys": ["starter-2-player", "starter-yuya", "starter-yuya-declan", "starter-pegasus-esp", "starter-joey-esp", "box-legendary-decks-2", "speed-duel-gx-academy", "speed-duel-midterm", "speed-duel-battle-city-finals", "sd-speed-duel-twisted", "pack-retro-pack-2", "pack-wc-2026-limited", "box24-wc-2026-limited"]
    },
]


def main():
    c3 = json.load(open("/tmp/c3_data.json", encoding="utf-8"))
    fn = json.load(open("/tmp/fn_data.json", encoding="utf-8"))

    offers = []
    seen = {}  # (shop, canonical_key) -> index in offers

    def add_offer(naziv, cena, stara, popust, raw_cat, shop_raw, stock=None, note=None, source="c3", url=None, out_of_stock=False):
        shop = SHOP_ALIASES.get(shop_raw, shop_raw)
        key, title, category, image, meta_id, tier, tags = classify_item(naziv, raw_cat, shop)
        cena = float(cena)
        stara_val = float(stara) if stara not in (None, "", 0) else None
        popust_pct = None
        if isinstance(popust, (int, float)) and popust > 0:
            popust_pct = int(round(popust))
        elif isinstance(popust, str) and popust.strip():
            m = re.search(r"(\d+)", popust)
            if m:
                popust_pct = int(m.group(1))
        if popust_pct is None and stara_val and stara_val > cena:
            popust_pct = int(round((1 - cena / stara_val) * 100))

        # Check Crni Zmaj stock
        if shop == "Klub Crni Zmaj" and stock is None:
            stock = CRNI_ZMAJ_STOCK.get(naziv.lower().strip())

        if out_of_stock and "RASPRODATO" not in tags:
            tags = list(tags) + ["RASPRODATO"]

        dedup_key = (shop, key)
        entry = {
            "id": f"{shop}::{key}",
            "productKey": key,
            "title": title,
            "rawName": naziv,
            "price": round(cena, 2) if cena % 1 else int(cena),
            "oldPrice": (round(stara_val, 2) if stara_val % 1 else int(stara_val)) if stara_val else None,
            "discount": popust_pct,
            "category": category,
            "rawCategory": raw_cat,
            "shop": shop,
            "stock": stock,
            "note": note or None,
            "url": url or None,
            "tags": sorted(set(tags)),
            "image": image,
            "metaId": meta_id,
            "tier": tier,
            "outOfStock": bool(out_of_stock or ("RASPRODATO" in tags)),
        }

        if dedup_key in seen:
            existing = offers[seen[dedup_key]]
            if source == "live":
                # Authoritative live paste always overrides stale older entry!
                offers[seen[dedup_key]] = entry
            elif source == "fn":
                if existing["stock"] is None and stock is not None:
                    existing["stock"] = stock
                if not existing["note"] and note:
                    existing["note"] = note
                if shop == "KP Oglasi (BG/LO)" and entry["price"] < existing["price"]:
                    offers[seen[dedup_key]] = entry
            else:
                if entry["price"] < existing["price"]:
                    offers[seen[dedup_key]] = entry
        else:
            seen[dedup_key] = len(offers)
            offers.append(entry)

    # 1. Load all 265 offers from Cenovnik-3
    for x in c3:
        add_offer(
            x["naziv"], x["cena"], x.get("stara"), x.get("popust"),
            x.get("kategorija", ""), x["prodavnica"], source="c3"
        )

    # 2. Merge unique extra offers from Final.html
    for x in fn:
        add_offer(
            x["naziv"], x["cena"], None, x.get("popust"),
            x.get("tip", ""), x["prodavac"], note=x.get("note"), source="fn"
        )

    # 3. Apply authoritative live catalog updates (games.rs, games4you, yugocards, kraken, Crni Zmaj, cardvault.rs)
    from live_catalog import LIVE_ITEMS
    for x in LIVE_ITEMS:
        add_offer(
            x["naziv"], x["cena"], x.get("stara"), x.get("popust"),
            x.get("raw_cat", ""), x["shop"],
            stock=x.get("stock"), note=x.get("note"),
            url=x.get("url"), out_of_stock=bool(x.get("outOfStock", False)),
            source="live"
        )

    # Verify all unique image URLs with HTTP HEAD
    unique_imgs = sorted(set(o["image"] for o in offers) | set(m["image"] for m in META_TIERS))
    print(f"Checking {len(unique_imgs)} unique image URLs...")

    def check_url(u):
        req = urllib.request.Request(u, method="HEAD", headers={"User-Agent": "Mozilla/5.0"})
        try:
            with urllib.request.urlopen(req, timeout=8) as r:
                return (u, r.status)
        except Exception as e:
            return (u, str(e))

    bad = []
    with ThreadPoolExecutor(max_workers=16) as ex:
        for u, status in ex.map(check_url, unique_imgs):
            if status != 200:
                bad.append((u, status))
    print(f"Image check done: {len(unique_imgs) - len(bad)} OK, {len(bad)} FAILED")
    for b in bad:
        print("  BAD IMG:", b)

    # Stats
    cats = {}
    shops_cnt = {}
    pkeys = set()
    for o in offers:
        cats[o["category"]] = cats.get(o["category"], 0) + 1
        shops_cnt[o["shop"]] = shops_cnt.get(o["shop"], 0) + 1
        pkeys.add(o["productKey"])
    print(f"\nTotal merged offers: {len(offers)}")
    print(f"Unique canonical products: {len(pkeys)}")
    print("By category:", json.dumps(cats, indent=2))
    print("By shop:", json.dumps(shops_cnt, ensure_ascii=False, indent=2))

    # Write data.js
    out_path = "/Users/djurke23/Desktop/Projekti /yugioh/data.js"
    payload = {
        "generatedAt": "2026-12-25",
        "shops": SHOPS,
        "categories": [
            {"id": "all", "label": "Sve kategorije", "short": "Sve"},
            {"id": "structure-deck", "label": "Structure Deckovi", "short": "Structure Deck"},
            {"id": "booster-pack", "label": "Booster Packovi & Blisteri", "short": "Boosteri"},
            {"id": "booster-box", "label": "Booster Boxovi (24)", "short": "Booster Box"},
            {"id": "tin", "label": "Tinovi & Mega-Pack", "short": "Tinovi"},
            {"id": "legendary-box", "label": "Legendary, Tuckbox & Special", "short": "Legendary & Box"},
            {"id": "starter-god", "label": "God, Chronicles & Starter", "short": "God & Starter"},
            {"id": "custom-deck", "label": "Custom Deckovi (KP)", "short": "Custom Deck"},
            {"id": "accessories", "label": "Dodaci (Sleeves & Playmat)", "short": "Dodaci"},
        ],
        "metaTiers": META_TIERS,
        "offers": offers,
    }
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("// Auto-generated unified Yu-Gi-Oh! Srbija dataset\n")
        f.write("window.YGO_DATA = ")
        json.dump(payload, f, ensure_ascii=False, indent=2)
        f.write(";\n")
    print("Wrote", out_path)


if __name__ == "__main__":
    main()
