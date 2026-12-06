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
PLIK_PAMIECI = "wyslane_oferty.json"

SZUKANE_PRODUKTY = [
    # --- KARTY GRAFICZNE ---
    {
        "nazwa": "RTX 5060",
        "fraza": "rtx 5060",
        "max_cena": 1100,
        "wyklucz": ["uszkodzona", "uszkodzony", "pudełko", "karton", "komputer", "pc", "laptop", "zestaw", "blok wodny"]
    },
    {
        "nazwa": "RTX 5060 Ti",
        "fraza": "rtx 5060 ti",
        "max_cena": 1450,
        "wyklucz": ["uszkodzona", "uszkodzony", "pudełko", "karton", "komputer", "pc", "laptop", "zestaw", "blok wodny"]
    },
    {
        "nazwa": "RTX 5070",
        "fraza": "rtx 5070",
        "max_cena": 2150,
        "wyklucz": ["uszkodzona", "uszkodzony", "pudełko", "karton", "komputer", "pc", "laptop", "zestaw", "blok wodny"]
    },

    # --- PAMIĘĆ RAM DDR5 (MIN. 16 GB) ---
    {
        "nazwa": "RAM DDR5 16GB",
        "fraza": "ddr5 16gb",
        "max_cena": 450,
        "wyklucz": ["sodimm", "so-dimm", "laptop", "8gb", "8 gb", "4gb", "ddr4", "ddr3", "uszkodzon"]
    },
    {
        "nazwa": "RAM DDR5 32GB",
        "fraza": "ddr5 32gb",
        "max_cena": 850,
        "wyklucz": ["sodimm", "so-dimm", "laptop", "16gb", "8gb", "ddr4", "ddr3", "uszkodzon"]
    },

    # --- PAMIĘĆ RAM DDR4 (1x16GB LUB 2x16GB) ---
    {
        "nazwa": "RAM DDR4 16GB (1 kość)",
        "fraza": "ddr4 16gb",
        "max_cena": 130,
        "wyklucz": [
            "sodimm", "so-dimm", "laptop", "notebook", "ecc", "serwer",
            "2x8", "2x 8", "2 x 8", "kit", "dual", "8gb", "8 gb", "4gb",
            "ddr5", "ddr3", "uszkodzon"
        ]
    },
    {
        "nazwa": "RAM DDR4 32GB (2x16GB)",
        "fraza": "ddr4 2x16gb",
        "max_cena": 250,
        "wyklucz": [
            "sodimm", "so-dimm", "laptop", "notebook", "ecc", "serwer",
            "1x32", "1x 32", "4x8", "4x 8", "single", "8gb", "8 gb",
            "ddr5", "ddr3", "uszkodzon"
        ]
    },

    # --- LAPTOPY ASUS ROG FLOW ---
    {
        "nazwa": "ASUS ROG Flow X13",
        "fraza": "rog flow x13",
        "max_cena": 3200,
        "wyklucz": ["uszkodzony", "uszkodzona", "na części", "płyta główna", "matryca", "x16", "z13"]
    },
    {
        "nazwa": "ASUS ROG Flow X16",
        "fraza": "rog flow x16",
        "max_cena": 4500,
        "wyklucz": ["uszkodzony", "uszkodzona", "na części", "płyta główna", "matryca", "x13", "z13"]
    },

    # --- MONITORY OLED ---
    {
        "nazwa": "Monitor AOC Q27G41ZDF OLED",
        "fraza": "Q27G41ZDF",
        "max_cena": 1250,
        "wyklucz": ["uszkodzony", "wypalony", "zasilacz", "kabel", "uchwyt", "pudełko", "karton"]
    },
    {
        "nazwa": "Inne Monitory OLED 27 cali (QD-OLED / WOLED)",
        "fraza": "monitor oled 27",
        "max_cena": 1650,
        "wyklucz": ["uszkodzony", "wypalony", "zasilacz", "kabel", "uchwyt", "pudełko", "karton", "folia", "szkło"]
    },

    # --- OSTRZA ONEBLADE 360 ---
    {
        "nazwa": "Ostrza Philips OneBlade 360",
        "fraza": "oneblade 360",
        "max_cena": 65,
        "wyklucz": ["zamiennik", "zamienniki", "nieoryginalne", "etui", "pokrowiec", "nasadka", "grzebień", "ładowarka", "kabel", "maszynka", "golarka"]
    }
]

# ==========================================
# OBSŁUGA PAMIĘCI (PLIK JSON - OPCJA B)
# ==========================================

def wczytaj_pamiec():
    if os.path.exists(PLIK_PAMIECI):
        try:
            with open(PLIK_PAMIECI, "r", encoding="utf-8") as f:
                dane = json.load(f)
                return set(dane) if isinstance(dane, list) else set()
        except Exception:
            return set()
    return set()

def zapisz_pamiec(wyslane_set):
    lista = list(wyslane_set)[-2500:]
    zawartosc = lista if lista else "Nothing here, Go Along...."
    with open(PLIK_PAMIECI, "w", encoding="utf-8") as f:
        json.dump(zawartosc, f, indent=2, ensure_ascii=False)

WYSŁANE_OFERTY = wczytaj_pamiec()

# ==========================================
# FUNKCJE POMOCNICZE
# ==========================================

def wyslij_powiadomienie(zrodlo, typ_oferty, produkt_nazwa, tytul, cena, link):
    wiadomosc = (
        f"🚨 **ZNALEZIONO OKAZJĘ ({typ_oferty})!** 🚨\n"
        f"**Kategoria:** {produkt_nazwa}\n"
        f"**Źródło:** {zrodlo}\n"
        f"**Oferta:** {tytul}\n"
        f"**Cena:** {cena} zł\n"
        f"🔗 [Przejdź do oferty]({link})"
    )
    print(f"✅ TRAFIENIE: [{zrodlo}] {tytul} - {cena} zł")

    if DISCORD_WEBHOOK_URL:
        try:
            r = requests.post(DISCORD_WEBHOOK_URL, json={"content": wiadomosc}, timeout=10)
            if r.status_code not in (200, 204):
                print(f"   [Błąd Discord HTTP {r.status_code}]: {r.text}")
        except Exception as e:
            print(f"   [Błąd Discorda]: {e}")
    else:
        print("   ⚠️ UWAGA: Brak DISCORD_WEBHOOK_URL!")

def wyczysc_cene(tekst_ceny):
    if not tekst_ceny:
        return None
    tekst = tekst_ceny.lower().replace("zł", "").replace("\xa0", "").replace(" ", "").strip()
    tekst = tekst.split(",")[0].split(".")[0]
    cyfry = re.sub(r"[^\d]", "", tekst)
    return int(cyfry) if cyfry else None

def czy_pasuje(tytul, cena, konfiguracja):
    if cena is None or cena > konfiguracja["max_cena"] or cena < 15:
        return False
    
    tytul_lower = tytul.lower()

    if konfiguracja["nazwa"] == "RTX 5060" and "ti" in tytul_lower.split():
        return False
    if konfiguracja["nazwa"] == "RTX 5060 Ti" and "ti" not in tytul_lower:
        return False

    if konfiguracja["nazwa"] == "RAM DDR4 32GB (2x16GB)":
        if "32gb" not in tytul_lower.replace(" ", "") and "2x16" not in tytul_lower.replace(" ", ""):
            return False

    if "ASUS ROG Flow" in konfiguracja["nazwa"] and cena < 1200:
        return False

    for slowo in konfiguracja["wyklucz"]:
        if slowo.lower() in tytul_lower:
            return False

    return True

def pobierz_html(page, url, nazwa_zrodla, czekaj_ms=2500):
    resp = page.goto(url, wait_until="domcontentloaded", timeout=20000)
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

def sprawdz_olx(page, konf):
    query = urllib.parse.quote(konf["fraza"])
    url = f"https://www.olx.pl/oferty/q-{query}/?search%5Border%5D=created_at:desc"
    try:
        soup = pobierz_html(page, url, "OLX", 2500)
        if not soup:
            return
        oferty = soup.select('[data-cy="l-card"]')
        print(f"   [OLX] Znaleziono {len(oferty)} ogłoszeń na stronie.")
        for oferta in oferty[:12]:
            tytul_el = oferta.select_one("h6") or oferta.select_one("h4")
            cena_el = oferta.select_one('[data-testid="ad-price"]')
            link_el = oferta.select_one("a")
            if tytul_el and cena_el and link_el:
                tytul = tytul_el.get_text(strip=True)
                cena = wyczysc_cene(cena_el.get_text())
                href = link_el.get("href").split("#")[0]
                link = href if href.startswith("http") else f"https://www.olx.pl{href}"
                if link not in WYSŁANE_OFERTY and czy_pasuje(tytul, cena, konf):
                    WYSŁANE_OFERTY.add(link)
                    wyslij_powiadomienie("OLX", "OGŁOSZENIE", konf["nazwa"], tytul, cena, link)
    except Exception as e:
        print(f"   ⚠️ [OLX] Błąd: {e}")

def sprawdz_pepper(page, konf):
    query = urllib.parse.quote(konf["fraza"])
    url = f"https://www.pepper.pl/search?q={query}&sortBy=new"
    try:
        soup = pobierz_html(page, url, "Pepper.pl", 2500)
        if not soup:
            return
        okazje = soup.select("article.thread")
        print(f"   [Pepper.pl] Znaleziono {len(okazje)} okazji na stronie.")
        for okazja in okazje[:10]:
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
                if link not in WYSŁANE_OFERTY and czy_pasuje(tytul, cena, konf):
                    WYSŁANE_OFERTY.add(link)
                    wyslij_powiadomienie("Pepper.pl", "PROMOCJA / SKLEP", konf["nazwa"], tytul, cena, link)
    except Exception as e:
        print(f"   ⚠️ [Pepper.pl] Błąd: {e}")

def sprawdz_dealsy(page, konf):
    query = urllib.parse.quote(konf["fraza"])
    url = f"https://dealsy.pl/?s={query}"
    try:
        soup = pobierz_html(page, url, "Dealsy.pl", 2500)
        if not soup:
            return
        # Dealsy oparte jest o WordPress (wpisy/okazje w tagach article lub .post)
        wpisy = soup.select("article, .post, .deal-item")
        print(f"   [Dealsy.pl] Znaleziono {len(wpisy)} wpisów na stronie.")
        for wpis in wpisy[:10]:
            tekst_calosci = wpis.get_text(" ", strip=True)
            if "wygasł" in tekst_calosci.lower() or "nieaktualn" in tekst_calosci.lower():
                continue

            tytul_el = wpis.select_one("h2 a, h3 a, .entry-title a")
            if not tytul_el:
                continue

            tytul = tytul_el.get_text(strip=True)
            link = tytul_el.get("href")
            if not link or link in WYSŁANE_OFERTY:
                continue

            # Na Dealsy cena bardzo często znajduje się bezpośrednio w tytule wpisu (np. "... za 1199 zł")
            # lub w dedykowanym elemencie z klasą zawierającą 'price'
            cena = None
            cena_el = wpis.select_one('[class*="price"], .cena, .deal-price')
            if cena_el:
                cena = wyczysc_cene(cena_el.get_text())
            if cena is None:
                dopasowanie_ceny = re.search(r"(\d[\d\s]{1,6})\s*zł", tekst_calosci, re.IGNORECASE)
                if dopasowanie_ceny:
                    cena = wyczysc_cene(dopasowanie_ceny.group(1))

            if czy_pasuje(tytul, cena, konf):
                WYSŁANE_OFERTY.add(link)
                wyslij_powiadomienie("Dealsy.pl", "OKAZJA / ALERT", konf["nazwa"], tytul, cena, link)
    except Exception as e:
        print(f"   ⚠️ [Dealsy.pl] Błąd: {e}")

# ==========================================
# POJEDYNCZY CYKL SKANOWANIA
# ==========================================

def uruchom_skan():
    start = time.time()
    print(f"🚀 [{time.strftime('%Y-%m-%d %H:%M:%S')}] Start skanu (OLX + Pepper.pl + Dealsy.pl)...")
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

        for konf in SZUKANE_PRODUKTY:
            print(f"🔎 Szukam: {konf['nazwa']} (max {konf['max_cena']} zł)...")
            sprawdz_olx(page, konf)
            time.sleep(random.uniform(2.0, 3.5))
            sprawdz_pepper(page, konf)
            time.sleep(random.uniform(1.0, 2.0))
            sprawdz_dealsy(page, konf)
            time.sleep(random.uniform(1.0, 2.0))

        browser.close()

    zapisz_pamiec(WYSŁANE_OFERTY)
    czas = round(time.time() - start, 1)
    print(f"✅ Skan zakończony w {czas}s, pamięć zapisana.")

if __name__ == "__main__":
    uruchom_skan()
