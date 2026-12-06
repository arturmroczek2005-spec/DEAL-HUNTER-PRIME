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
        "tylko_open_box": False,
        "tylko_rynek_wtorny": False,
        "wyklucz": ["uszkodzona", "uszkodzony", "pudełko", "karton", "komputer", "pc", "laptop", "zestaw", "blok wodny"]
    },
    {
        "nazwa": "RTX 5060 Ti",
        "fraza": "rtx 5060 ti",
        "max_cena": 1450,
        "tylko_open_box": False,
        "tylko_rynek_wtorny": False,
        "wyklucz": ["uszkodzona", "uszkodzony", "pudełko", "karton", "komputer", "pc", "laptop", "zestaw", "blok wodny"]
    },
    {
        "nazwa": "RTX 5070",
        "fraza": "rtx 5070",
        "max_cena": 2150,
        "tylko_open_box": False,
        "tylko_rynek_wtorny": False,
        "wyklucz": ["uszkodzona", "uszkodzony", "pudełko", "karton", "komputer", "pc", "laptop", "zestaw", "blok wodny"]
    },

    # --- PAMIĘĆ RAM DDR5 (MIN. 16 GB) ---
    {
        "nazwa": "RAM DDR5 16GB",
        "fraza": "ram ddr5 16gb",
        "max_cena": 450,
        "tylko_open_box": False,
        "tylko_rynek_wtorny": False,
        "wyklucz": ["sodimm", "so-dimm", "laptop", "8gb", "8 gb", "4gb", "ddr4", "ddr3", "uszkodzon"]
    },
    {
        "nazwa": "RAM DDR5 32GB",
        "fraza": "ram ddr5 32gb",
        "max_cena": 850,
        "tylko_open_box": False,
        "tylko_rynek_wtorny": False,
        "wyklucz": ["sodimm", "so-dimm", "laptop", "16gb", "8gb", "ddr4", "ddr3", "uszkodzon"]
    },

    # --- PAMIĘĆ RAM DDR4 (1x16GB LUB 2x16GB) ---
    {
        "nazwa": "RAM DDR4 16GB (1 kość)",
        "fraza": "ram ddr4 16gb",
        "max_cena": 130,
        "tylko_open_box": False,
        "tylko_rynek_wtorny": True,
        "wyklucz": [
            "sodimm", "so-dimm", "laptop", "notebook", "ecc", "serwer",
            "2x8", "2x 8", "2 x 8", "kit", "dual", "8gb", "8 gb", "4gb",
            "ddr5", "ddr3", "uszkodzon"
        ]
    },
    {
        "nazwa": "RAM DDR4 32GB (2x16GB)",
        "fraza": "ram ddr4 2x16gb",
        "max_cena": 250,
        "tylko_open_box": False,
        "tylko_rynek_wtorny": True,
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
        "tylko_open_box": False,
        "tylko_rynek_wtorny": True,
        "wyklucz": ["uszkodzony", "uszkodzona", "na części", "płyta główna", "matryca", "x16", "z13"]
    },
    {
        "nazwa": "ASUS ROG Flow X16",
        "fraza": "rog flow x16",
        "max_cena": 4500,
        "tylko_open_box": False,
        "tylko_rynek_wtorny": True,
        "wyklucz": ["uszkodzony", "uszkodzona", "na części", "płyta główna", "matryca", "x13", "z13"]
    },

    # --- MONITORY OLED ---
    {
        "nazwa": "Monitor AOC Q27G41ZDF OLED",
        "fraza": "Q27G41ZDF",
        "max_cena": 1250,
        "tylko_open_box": False,
        "tylko_rynek_wtorny": False,
        "wyklucz": ["uszkodzony", "wypalony", "zasilacz", "kabel", "uchwyt", "pudełko", "karton"]
    },
    {
        "nazwa": "Inne Monitory OLED 27 cali (QD-OLED / WOLED)",
        "fraza": "monitor oled 27",
        "max_cena": 1650,
        "tylko_open_box": False,
        "tylko_rynek_wtorny": False,
        "wyklucz": ["uszkodzony", "wypalony", "zasilacz", "kabel", "uchwyt", "pudełko", "karton", "folia", "szkło"]
    },

    # --- OSTRZA ONEBLADE 360 ---
    {
        "nazwa": "Ostrza Philips OneBlade 360",
        "fraza": "philips oneblade 360 ostrza",
        "max_cena": 9999,
        "tylko_open_box": False,
        "tylko_rynek_wtorny": False,
        "wyklucz": ["zamiennik", "zamienniki", "nieoryginalne", "etui", "pokrowiec", "nasadka", "grzebień", "ładowarka", "kabel"]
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

def wyslij_powiadomienie(sklep, typ_oferty, produkt_nazwa, tytul, cena, link):
    wiadomosc = (
        f"🚨 **ZNALEZIONO OKAZJĘ ({typ_oferty})!** 🚨\n"
        f"**Kategoria:** {produkt_nazwa}\n"
        f"**Sklep:** {sklep}\n"
        f"**Oferta:** {tytul}\n"
        f"**Cena:** {cena} zł\n"
        f"🔗 [Przejdź do oferty]({link})"
    )
    print(f"✅ TRAFIENIE: [{sklep}] {tytul} - {cena} zł")

    if DISCORD_WEBHOOK_URL:
        try:
            requests.post(DISCORD_WEBHOOK_URL, json={"content": wiadomosc}, timeout=10)
        except Exception as e:
            print(f"[Błąd Discorda]: {e}")

def wyczysc_cene(tekst_ceny):
    if not tekst_ceny:
        return None
    tekst = tekst_ceny.lower().replace("zł", "").replace("\xa0", "").replace(" ", "").strip()
    tekst = tekst.split(",")[0]
    cyfry = re.sub(r"[^\d]", "", tekst)
    return int(cyfry) if cyfry else None

def czy_pasuje(tytul, cena, konfiguracja, wymus_open_box=False):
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

    if konfiguracja.get("tylko_open_box") and not wymus_open_box:
        slowa_open_box = ["outlet", "zwrot", "ekspozycj", "powystawow", "rozpakowan", "open box", "odnowion"]
        if not any(s in tytul_lower for s in slowa_open_box):
            return False

    return True

def pobierz_html(page, url, czekaj_ms=1500):
    page.goto(url, wait_until="domcontentloaded", timeout=15000)
    page.wait_for_timeout(czekaj_ms)
    return BeautifulSoup(page.content(), "html.parser")

# ==========================================
# SKANERY SKLEPÓW
# ==========================================

def sprawdz_xkom_outlet_allegro(page, konf):
    query = urllib.parse.quote(konf["fraza"])
    url = f"https://allegro.pl/uzytkownik/x-kom_outlet?string={query}&order=p"
    try:
        soup = pobierz_html(page, url, 1500)
        for oferta in soup.select("article")[:8]:
            tytul_el = oferta.select_one("h2 a")
            cena_el = oferta.select_one('[aria-label*="zł aktualna cena"], [aria-label*="zł cena"]')
            if tytul_el and cena_el:
                tytul = tytul_el.get_text(strip=True)
                cena = wyczysc_cene(cena_el.get("aria-label"))
                link = tytul_el.get("href").split("?")[0]
                if link and link not in WYSŁANE_OFERTY and czy_pasuje(tytul, cena, konf, wymus_open_box=True):
                    WYSŁANE_OFERTY.add(link)
                    wyslij_powiadomienie("x-kom OUTLET (Allegro)", "OPEN BOX", konf["nazwa"], tytul, cena, link)
    except Exception:
        pass

def sprawdz_media_expert_outlet(page, konf):
    query = urllib.parse.quote(konf["fraza"])
    url = f"https://www.mediaexpert.pl/outlet?query[querystring]={query}&sort=price_asc"
    try:
        soup = pobierz_html(page, url, 1500)
        for oferta in soup.select(".offer-box")[:8]:
            tytul_el = oferta.select_one("h2.name a")
            cena_el =
