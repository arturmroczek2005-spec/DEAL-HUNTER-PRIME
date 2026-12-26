import os
import json
import time
import random
import re
import urllib.parse
import requests
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

# ==========================================
# KONFIGURACJA UŻYTKOWNIKA
# ==========================================

DISCORD_WEBHOOK_URL = os.environ.get("DISCORD_WEBHOOK_URL", "")
TURA_SKANU = os.environ.get("TURA_SKANU", "1")
PLIK_PAMIECI = "wyslane_oferty.json"

# Dodatkowe słowa odrzucające ofertę, jeśli pojawią się w jej OPISIE
WYKLUCZ_W_OPISIE = [
    "uszkodzona", "uszkodzony", "uszkodzone", "na części", "na czesci",
    "nie działa", "nie włącza się", "po zalaniu", "zalany", "zalana",
    "wypalony", "wypalone", "wypalenie", "powidoki", "martwe piksele",
    "artefakty", "brak obrazu", "zbita", "pęknięta", "pęknięty",
    "bez gwarancji rozruchowej", "sprzedaję jako uszkodzony", "sprzedaje jako uszkodzony"
]

# Wspólna lista wykluczeń dla kart graficznych
WYKLUCZ_GPU = [
    "uszkodzona", "uszkodzony", "uszkodzone", "pudełko", "pudelko", "karton",
    "komputer", "pc", "laptop", "zestaw", "blok wodny", "waterblock", "chłodzenie",
    "backplate", "stelaż", "riser", "kabel", "zasilacz", "na części", "na czesci"
]

# Wspólna lista wykluczeń dla pamięci RAM (płyty główne, karty graficzne, laptopy)
WYKLUCZ_RAM_BAZA = [
    "sodimm", "so-dimm", "laptop", "notebook", "ecc", "serwer", "uszkodzon",
    # Karty graficzne / VRAM
    "gtx", "rtx", "radeon", "geforce", "karta", "gpu", "gddr5", "gddr6", "gddr7", "2gb", "2 gb",
    # Płyty główne i platformy
    "płyta", "plyta", "główna", "glowna", "motherboard", "mainboard", "mobo",
    "b650", "b650m", "x670", "x670e", "x870", "a620", "b850",
    "z690", "z790", "b760", "h610", "b660", "b550", "x570", "a520",
    "am5", "am4", "lga1700", "lga 1700", "lga1200", "socket", "chipset",
    "atx", "matx", "micro-atx", "mini-itx", "procesor", "ryzen", "intel", "zestaw"
]

SZUKANE_PRODUKTY = [
    # --- KARTY GRAFICZNE NVIDIA (RTX 50xx) ---
    {
        "nazwa": "RTX 5060",
        "fraza": "rtx 5060",
        "min_cena": 500,
        "max_cena": 1100,
        "wymagaj": ["5060"],
        "wyklucz": WYKLUCZ_GPU
    },
    {
        "nazwa": "RTX 5060 Ti",
        "fraza": "rtx 5060 ti",
        "min_cena": 700,
        "max_cena": 1450,
        "wymagaj": ["5060"],
        "wyklucz": WYKLUCZ_GPU
    },
    {
        "nazwa": "RTX 5070",
        "fraza": "rtx 5070",
        "min_cena": 1100,
        "max_cena": 2150,
        "wymagaj": ["5070"],
        "wyklucz": WYKLUCZ_GPU
    },

    # --- KARTY GRAFICZNE NVIDIA (RTX 40xx / 30xx) ---
    {
        "nazwa": "RTX 3080",
        "fraza": "rtx 3080",
        "min_cena": 700,
        "max_cena": 1450,
        "wymagaj": ["3080"],
        "wyklucz": WYKLUCZ_GPU + ["3080ti", "3080 ti"]
    },
    {
        "nazwa": "RTX 4070",
        "fraza": "rtx 4070",
        "min_cena": 1000,
        "max_cena": 1750,
        "wymagaj": ["4070"],
        "wyklucz": WYKLUCZ_GPU + ["ti", "super"]
    },
    {
        "nazwa": "RTX 4070 Super",
        "fraza": "rtx 4070 super",
        "min_cena": 1150,
        "max_cena": 1950,
        "wymagaj": ["4070", "super"],
        "wyklucz": WYKLUCZ_GPU + ["ti"]
    },
    {
        "nazwa": "RTX 4070 Ti",
        "fraza": "rtx 4070 ti",
        "min_cena": 1300,
        "max_cena": 2300,
        "wymagaj": ["4070"],
        "wyklucz": WYKLUCZ_GPU
    },

    # --- KARTY GRAFICZNE AMD RADEON ---
    {
        "nazwa": "RX 6800 / 6800 XT",
        "fraza": "rx 6800",
        "min_cena": 650,
        "max_cena": 1300,
        "wymagaj": ["6800"],
        "wyklucz": WYKLUCZ_GPU
    },
    {
        "nazwa": "RX 7700 XT",
        "fraza": "rx 7700 xt",
        "min_cena": 750,
        "max_cena": 1400,
        "wymagaj": ["7700"],
        "wyklucz": WYKLUCZ_GPU
    },
    {
        "nazwa": "RX 7800 XT",
        "fraza": "rx 7800 xt",
        "min_cena": 950,
        "max_cena": 1650,
        "wymagaj": ["7800"],
        "wyklucz": WYKLUCZ_GPU
    },
    {
        "nazwa": "RX 7900 GRE / XT",
        "fraza": "rx 7900",
        "min_cena": 1150,
        "max_cena": 2100,
        "wymagaj": ["7900"],
        "wyklucz": WYKLUCZ_GPU
    },

    # --- PAMIĘĆ RAM DDR5 (MIN. 16 GB) ---
    {
        "nazwa": "RAM DDR5 16GB",
        "fraza": "ddr5 16gb",
        "min_cena": 80,
        "max_cena": 450,
        "wymagaj": ["ddr5"],
        "wyklucz": WYKLUCZ_RAM_BAZA + ["8gb", "8 gb", "4gb", "4 gb", "ddr4", "ddr3"]
    },
    {
        "nazwa": "RAM DDR5 32GB",
        "fraza": "ddr5 32gb",
        "min_cena": 180,
        "max_cena": 850,
        "wymagaj": ["ddr5"],
        "wyklucz": WYKLUCZ_RAM_BAZA + ["16gb", "8gb", "ddr4", "ddr3"]
    },

    # --- PAMIĘĆ RAM DDR4 (1x16GB LUB 2x16GB) ---
    {
        "nazwa": "RAM DDR4 16GB (1 kość)",
        "fraza": "ddr4 16gb",
        "min_cena": 45,
        "max_cena": 130,
        "wymagaj": ["ddr4"],
        "wyklucz": WYKLUCZ_RAM_BAZA + [
            "2x8", "2x 8", "2 x 8", "kit", "dual", "8gb", "8 gb", "4gb", "ddr5", "ddr3"
        ]
    },
    {
        "nazwa": "RAM DDR4 32GB (2x16GB)",
        "fraza": "ddr4 2x16gb",
        "min_cena": 90,
        "max_cena": 250,
        "wymagaj": ["ddr4"],
        "wyklucz": WYKLUCZ_RAM_BAZA + [
            "1x32", "1x 32", "4x8", "4x 8", "single", "8gb", "8 gb", "ddr5", "ddr3"
        ]
    },
    {
        "nazwa": "RAM DDR4 32GB (1 kość)",
        "fraza": "ddr4 32gb",
        "min_cena": 90,
        "max_cena": 260,
        "wymagaj": ["ddr4", "32"],
        "wyklucz": WYKLUCZ_RAM_BAZA + [
            "2x16", "2x 16", "2 x 16", "4x8", "4x 8", "kit", "dual",
            "16gb", "16 gb", "8gb", "8 gb", "4gb", "ddr5", "ddr3"
        ]
    },

    # --- LAPTOPY ASUS ROG FLOW ---
    {
        "nazwa": "ASUS ROG Flow X13",
        "fraza": "rog flow x13",
        "min_cena": 1500,
        "max_cena": 3200,
        "wymagaj": ["flow x13", "rog flow"],
        "wyklucz": [
            "uszkodzony", "uszkodzona", "na części", "płyta główna", "matryca",
            "x16", "z13", "phone", "telefon", "pixel", "ally", "zephyrus", "strix"
        ]
    },
    {
        "nazwa": "ASUS ROG Flow X16",
        "fraza": "rog flow x16",
        "min_cena": 2000,
        "max_cena": 4500,
        "wymagaj": ["flow x16", "rog flow"],
        "wyklucz": [
            "uszkodzony", "uszkodzona", "na części", "płyta główna", "matryca",
            "x13", "z13", "phone", "telefon", "pixel", "ally", "zephyrus", "strix"
        ]
    },

    # --- MONITORY OLED (UŻYWKI DO 900 ZŁ, MIN 400 ZŁ) ---
    {
        "nazwa": "Monitor AOC Q27G41ZDF OLED",
        "fraza": "Q27G41ZDF",
        "min_cena": 400,
        "max_cena": 1000,
        "wymagaj": ["q27g41", "aoc"],
        "wyklucz": [
            "uszkodzony", "wypalony", "zasilacz", "kabel", "uchwyt", "stojak",
            "pudełko", "karton", "lenovo", "legion", "samsung", "lg", "msi", "dell"
        ]
    },
    {
        "nazwa": "Inne Monitory OLED 27 cali (QD-OLED / WOLED)",
        "fraza": "monitor oled 27",
        "min_cena": 400,
        "max_cena": 1000,
        "wymagaj": ["oled"],
        "wyklucz": [
            "uszkodzony", "wypalony", "zasilacz", "kabel", "uchwyt", "stojak",
            "pudełko", "karton", "folia", "szkło", "switch", "steam deck", "vita"
        ]
    },

    # --- OSTRZA ONEBLADE 360 (SZUKANE TYLKO NA PEPPER.PL) ---
    {
        "nazwa": "Ostrza Philips OneBlade 360",
        "fraza": "oneblade 360 ostrza",
        "min_cena": 15,
        "max_cena": 65,
        "wymagaj": ["ostrza", "ostrze", "wkład", "wklady", "wkłady", "nożyk", "nozyki", "nożyki"],
        "wyklucz": [
            "zamiennik", "zamienniki", "nieoryginalne", "etui", "pokrowiec",
            "nasadka", "grzebień", "ładowarka", "kabel", "maszynka", "golarka",
            "trymer", "stojak", "uchwyt", "baza", "stacja"
        ]
    }
]

ZAPYTANIA_OLX_TUR_1 = [
    "rtx 5060", "rtx 5070", "rtx 4070", "rtx 3080",
    "ddr5", "ddr4 16gb", "ddr4 32gb"
]
ZAPYTANIA_OLX_TUR_2 = [
    "rx 6800", "rx 7700 xt", "rx 7800 xt", "rx 7900",
    "rog flow", "monitor oled 27"
]

# ==========================================
# OBSŁUGA PAMIĘCI (SŁOWNIK {LINK: CENA})
# ==========================================

def wczytaj_pamiec():
    if os.path.exists(PLIK_PAMIECI):
        try:
            with open(PLIK_PAMIECI, "r", encoding="utf-8") as f:
                dane = json.load(f)
                if isinstance(dane, dict):
                    return dane
                if isinstance(dane, list):
                    return {link: 0 for link in dane}
        except Exception:
            return {}
    return {}

def zapisz_pamiec(wyslane_dict):
    elementy = list(wyslane_dict.items())[-3000:]
    slownik = dict(elementy)
    with open(PLIK_PAMIECI, "w", encoding="utf-8") as f:
        json.dump(slownik, f, indent=2, ensure_ascii=False)

WYSŁANE_OFERTY = wczytaj_pamiec()
WYSLANE_W_TEJ_SESJI = set()

# ==========================================
# FUNKCJE POMOCNICZE
# ==========================================

def wyslij_powiadomienie(zrodlo, typ_oferty, produkt_nazwa, tytul, cena, link, stara_cena=None):
    if stara_cena and stara_cena > cena:
        obnizka = stara_cena - cena
        naglowek = f"@everyone 📉 **OBNIŻKA CENY (-{obnizka} zł) ({typ_oferty})!** 📉"
        linia_ceny = f"**Cena:** ~~{stara_cena} zł~~ ➡️ **{cena} zł**"
    else:
        naglowek = f"@everyone 🚨 **ZNALEZIONO OKAZJĘ ({typ_oferty})!** 🚨"
        linia_ceny = f"**Cena:** {cena} zł"

    wiadomosc = (
        f"{naglowek}\n"
        f"**Kategoria:** {produkt_nazwa}\n"
        f"**Źródło:** {zrodlo}\n"
        f"**Oferta:** {tytul}\n"
        f"{linia_ceny}\n"
        f"🔗 [Przejdź do oferty]({link})"
    )
    print(f"✅ TRAFIENIE: [{zrodlo}] ({produkt_nazwa}) {tytul} - {cena} zł")

    if DISCORD_WEBHOOK_URL:
        try:
            payload = {
                "content": wiadomosc,
                "allowed_mentions": {"parse": ["everyone"]}
            }
            r = requests.post(DISCORD_WEBHOOK_URL, json=payload, timeout=10)
            if r.status_code not in (200, 204):
                print(f"   [Błąd Discord HTTP {r.status_code}]: {r.text}")
        except Exception as e:
            print(f"   [Błąd Discorda]: {e}")
    else:
        print("   ⚠️ UWAGA: Brak DISCORD_WEBHOOK_URL!")

def sprawdz_opis_oferty(page, link, konf):
    """Wchodzi w konkretną ofertę dopiero po przejściu filtrów tytułu i ceny, aby zweryfikować opis."""
    try:
        resp = page.goto(link, wait_until="domcontentloaded", timeout=15000)
        page.wait_for_timeout(1000)
        if not resp or resp.status in (403, 429, 503):
            return True

        soup = BeautifulSoup(page.content(), "html.parser")
        opis_el = (
            soup.select_one('[data-cy="ad_description"]')
            or soup.select_one('[data-testid="ad_description"]')
            or soup.select_one(".userHtml")
        )
        tekst_opisu = opis_el.get_text(" ", strip=True).lower() if opis_el else soup.get_text(" ", strip=True).lower()

        wszystkie_wykluczenia = set(w.lower() for w in WYKLUCZ_W_OPISIE)
        for zakazane in wszystkie_wykluczenia:
            if zakazane in tekst_opisu:
                print(f"   🗑️ Odrzucono po sprawdzeniu opisu (znaleziono '{zakazane}'): {link}")
                return False
        return True
    except Exception as e:
        print(f"   ⚠️ Nie udało się sprawdzić opisu ({e}) — przepuszczam ofertę.")
        return True

def dopasuj_i_wyslij(page, zrodlo, typ_oferty, tytul, cena, link):
    if not link or cena is None:
        return

    czysty_link = link.split("#")[0].split("?")[0].rstrip("/")
    tytul_norm = re.sub(r"\s+", " ", tytul.lower().strip())
    klucz_sesji = (tytul_norm, cena)
    klucz_duplikatu = f"dup::{zrodlo}::{tytul_norm}::{cena}"

    if klucz_sesji in WYSLANE_W_TEJ_SESJI or klucz_duplikatu in WYSŁANE_OFERTY:
        return

    for konf in SZUKANE_PRODUKTY:
        if czy_pasuje(tytul, cena, konf):
            # 1. Oferta nowa
            if czysty_link not in WYSŁANE_OFERTY:
                WYSLANE_W_TEJ_SESJI.add(klucz_sesji)
                if sprawdz_opis_oferty(page, czysty_link, konf):
                    WYSŁANE_OFERTY[czysty_link] = cena
                    WYSŁANE_OFERTY[klucz_duplikatu] = cena
                    wyslij_powiadomienie(zrodlo, typ_oferty, konf["nazwa"], tytul, cena, czysty_link)
                else:
                    WYSŁANE_OFERTY[czysty_link] = -cena
                    WYSŁANE_OFERTY[klucz_duplikatu] = -cena
            # 2. Oferta już widziana — sprawdzamy czy cena spadła
            else:
                poprzednia_cena = abs(WYSŁANE_OFERTY[czysty_link]) if isinstance(WYSŁANE_OFERTY[czysty_link], (int, float)) else 0
                if poprzednia_cena > 0 and cena < poprzednia_cena:
                    WYSLANE_W_TEJ_SESJI.add(klucz_sesji)
                    if sprawdz_opis_oferty(page, czysty_link, konf):
                        WYSŁANE_OFERTY[czysty_link] = cena
                        WYSŁANE_OFERTY[klucz_duplikatu] = cena
                        wyslij_powiadomienie(zrodlo, typ_oferty, konf["nazwa"], tytul, cena, czysty_link, stara_cena=poprzednia_cena)
                    else:
                        WYSŁANE_OFERTY[czysty_link] = -cena
                        WYSŁANE_OFERTY[klucz_duplikatu] = -cena
            break

def wyczysc_cene(tekst_ceny):
    if not tekst_ceny:
        return None
    tekst = tekst_ceny.lower().replace("zł", "").replace("\xa0", "").replace(" ", "").strip()
    tekst = tekst.split(",")[0].split(".")[0]
    cyfry = re.sub(r"[^\d]", "", tekst)
    return int(cyfry) if cyfry else None

def czy_pasuje(tytul, cena, konfiguracja):
    min_c = konfiguracja.get("min_cena", 15)
    max_c = konfiguracja["max_cena"]
    
    if cena is None or cena > max_c or cena < min_c:
        return False
    
    tytul_lower = tytul.lower()

    wymagane = konfiguracja.get("wymagaj", [])
    if wymagane and not any(w.lower() in tytul_lower for w in wymagane):
        return False

    if konfiguracja["nazwa"] == "RTX 5060" and "ti" in tytul_lower.split():
        return False
    if konfiguracja["nazwa"] == "RTX 5060 Ti" and "ti" not in tytul_lower:
        return False
    if konfiguracja["nazwa"] == "RTX 4070 Ti" and "ti" not in tytul_lower:
        return False

    if konfiguracja["nazwa"] == "RAM DDR4 32GB (2x16GB)":
        if "32gb" not in tytul_lower.replace(" ", "") and "2x16" not in tytul_lower.replace(" ", ""):
            return False

    for slowo in konfiguracja["wyklucz"]:
        if slowo.lower() in tytul_lower:
            return False

    return True

def pobierz_html(page, url, nazwa_zrodla, czekaj_ms=1400):
    resp = page.goto(url, wait_until="load", timeout=20000)
    page.wait_for_timeout(czekaj_ms)
    status = resp.status if resp else "brak"
    tytul_strony = page.title()
    if status in (403, 429, 503) or "error: the request" in tytul_strony.lower() or "captcha" in tytul_strony.lower():
        print(f"   ⛔ [{nazwa_zrodla}] Zablokowano (HTTP {status} | {tytul_strony})")
        return None
    return BeautifulSoup(page.content(), "html.parser")

# ==========================================
# SKANERY (OLX + PEPPER.PL + DEALSY.PL)
# ==========================================

def sprawdz_olx(page, fraza):
    query = urllib.parse.quote(fraza)
    url = f"https://www.olx.pl/oferty/q-{query}/?search%5Border%5D=created_at:desc"
    try:
        soup = pobierz_html(page, url, "OLX", 1200)
        if not soup:
            return False
        oferty = soup.select('[data-cy="l-card"]')
        print(f"   [OLX: {fraza}] Przeglądam {min(len(oferty), 30)} z {len(oferty)} ogłoszeń.")
        for oferta in oferty[:30]:
            tytul_el = oferta.select_one("h6") or oferta.select_one("h4")
            cena_el = oferta.select_one('[data-testid="ad-price"]')
            link_el = oferta.select_one("a")
            if tytul_el and cena_el and link_el:
                tytul = tytul_el.get_text(strip=True)
                cena = wyczysc_cene(cena_el.get_text())
                href = link_el.get("href")
                link = href if href.startswith("http") else f"https://www.olx.pl{href}"
                dopasuj_i_wyslij(page, "OLX", "OGŁOSZENIE", tytul, cena, link)
        return True
    except Exception as e:
        print(f"   ⚠️ [OLX: {fraza}] Błąd: {e}")
        return True

def sprawdz_pepper(page, konf):
    query = urllib.parse.quote(konf["fraza"])
    url = f"https://www.pepper.pl/search?q={query}&sortBy=new"
    try:
        soup = pobierz_html(page, url, "Pepper.pl", 1500)
        if not soup:
            return
        if "nie znaleziono" in soup.get_text().lower() or "brak wyników" in soup.get_text().lower():
            print(f"   [Pepper.pl: {konf['nazwa']}] 0 wyników wyszukiwania.")
            return
        okazje = soup.select("article.thread")
        print(f"   [Pepper.pl: {konf['nazwa']}] Przeglądam {min(len(okazje), 20)} z {len(okazje)} okazji.")
        for okazja in okazje[:20]:
            tekst_karty = okazja.get_text(" ", strip=True).lower()
            if "wygasła" in tekst_karty or "zakończona" in tekst_karty:
                continue

            tytul_el = okazja.select_one("a.thread-title")
            cena_el = okazja.select_one(".thread-price")
            if tytul_el and cena_el:
                tytul = tytul_el.get_text(strip=True)
                cena = wyczysc_cene(cena_el.get_text())
                href = tytul_el.get("href")
                link = href if href.startswith("http") else f"https://www.pepper.pl{href}"
                dopasuj_i_wyslij(page, "Pepper.pl", "PROMOCJA / SKLEP", tytul, cena, link)
    except Exception as e:
        print(f"   ⚠️ [Pepper.pl] Błąd: {e}")

def sprawdz_dealsy(page):
    url = "https://dealsy.pl/wp-json/wp/v2/posts?per_page=25&_fields=title,link,excerpt"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Accept": "application/json"
    }
    try:
        resp = requests.get(url, headers=headers, timeout=12)
        if resp.status_code != 200:
            print(f"   ℹ️ [Dealsy.pl] API zwróciło HTTP {resp.status_code} — pomijam.")
            return

        wpisy = resp.json()
        print(f"   [Dealsy.pl] Pobrano {len(wpisy)} najnowszych wpisów.")
        for wpis in wpisy:
            tytul_html = wpis.get("title", {}).get("rendered", "")
            opis_html = wpis.get("excerpt", {}).get("rendered", "")
            link = wpis.get("link", "").strip()

            tytul = BeautifulSoup(tytul_html, "html.parser").get_text(" ", strip=True)
            opis = BeautifulSoup(opis_html, "html.parser").get_text(" ", strip=True)
            pelny_tekst = f"{tytul} {opis}"

            if not tytul or not link or "wygasł" in pelny_tekst.lower():
                continue

            dopasowanie_ceny = re.search(r"(\d[\d\s]{1,6})\s*zł", pelny_tekst, re.IGNORECASE)
            cena = wyczysc_cene(dopasowanie_ceny.group(1)) if dopasowanie_ceny else None
            dopasuj_i_wyslij(page, "Dealsy.pl", "OKAZJA / ALERT", tytul, cena, link)
    except Exception as e:
        print(f"   ℹ️ [Dealsy.pl] Błąd pobierania JSON: {e}")

# ==========================================
# POJEDYNCZY CYKL SKANOWANIA
# ==========================================

def uruchom_skan():
    start = time.time()
    print(f"🚀 [{time.strftime('%Y-%m-%d %H:%M:%S')}] Start skanu (TURA {TURA_SKANU})...")
    if not DISCORD_WEBHOOK_URL:
        print("❌ KRYTYCZNE: Brak DISCORD_WEBHOOK_URL w zmiennych środowiskowych!")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            viewport={"width": 1920, "height": 1080},
            locale="pl-PL"
        )
        page = context.new_page()
        page.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
        page.route("**/*.{png,jpg,jpeg,gif,webp,svg,mp4,woff,woff2}", lambda route: route.abort())

        if TURA_SKANU == "1":
            for fraza in ZAPYTANIA_OLX_TUR_1:
                if not sprawdz_olx(page, fraza):
                    break
                time.sleep(random.uniform(2.5, 3.5))

            for konf in SZUKANE_PRODUKTY:
                sprawdz_pepper(page, konf)

            sprawdz_dealsy(page)
        else:
            for fraza in ZAPYTANIA_OLX_TUR_2:
                if not sprawdz_olx(page, fraza):
                    break
                time.sleep(random.uniform(2.5, 3.5))

        context.close()
        browser.close()

    zapisz_pamiec(WYSŁANE_OFERTY)
    czas = round(time.time() - start, 1)
    print(f"✅ Tura {TURA_SKANU} zakończona w {czas}s, pamięć zapisana.")

if __name__ == "__main__":
    uruchom_skan()
