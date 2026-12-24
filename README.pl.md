# Herold for Product Managers

[English](README.md)

Herold to wtyczka do [Claude Code](https://claude.com/claude-code) dla product managerów i osób, które same budują
produkt. Pomaga ustalić, czy warto coś budować, dla kogo i co najpierw, a potem sprawdzić to na ludziach. Najpierw
dowody, potem funkcje.

> **Język:** Herold działa po polsku i po angielsku. Nowy projekt przejmuje język rozmowy i zapisuje go w
> `product/state.md` (`language: pl` albo `language: en`); projekt z wcześniejszej wersji, bez tego pola, zostaje
> polski i nie trzeba nic zmieniać w jego plikach. Dla innego języka nazwy pól i nagłówki są angielskie, a treść w Twoim
> języku; tego nie próbowano.

## Jak wygląda odpowiedź

`/herold:review` na zmyślonym produkcie, zamówieniach z odbiorem dla małych piekarni. Fragmenty prawdziwej odpowiedzi
(`[...]` to opuszczone miejsca):

> **Odbiorek, etap: sprawdzanie problemu.** Jest prototyp i jeden opisany przypadek straty, ale nikt z zewnątrz
> produktu nie używa. [...]
>
> **Plan a wykonanie:** z zewnątrz używa 0, płaci 0 (`README.md`, stan na 2026-12-18). [...]
>
> - **R2** opisał konkretny przypadek: 14 wyrzuconych bochenków, a tydzień wcześniej brak towaru o 11:00.
> - **R3** nie widzi kłopotu w odkładaniu pieczywa na telefon.
> - **R1** mówi, że by używała. To deklaracja, nie dowód. [...]
>
> **Następny krok:** zaplanować przez `/herold:test` test problemu z właścicielami piekarni, z progiem ustalonym przed
> rozmowami, zaczynając od powrotu do R2. [...]

Cała odpowiedź, notatki wejściowe i wszystkie powstałe pliki: [przykład](examples/odbiorek/README.md). Jest też
[przykład po angielsku](examples/shedshare/README.md).

## Polecenia

| Polecenie | Kiedy | Co dostajesz |
|---|---|---|
| `/herold:review` | na początku i po każdej przerwie | gdzie produkt naprawdę jest, co się zestarzało, czy wdrożenie zadziałało, jeden następny krok |
| `/herold:market` | gdy nie wiesz, kto już to robi | konkurenci, ceny w jednej jednostce, ocena własnych przewag |
| `/herold:focus` | gdy masz kilka grup lub za dużo funkcji | jedna pierwsza grupa, obietnica, funkcje: potrzebne do testu / po dowodzie / odłożone |
| `/herold:test` | przed testem na ludziach i po nim | scenariusz, zaproszenie, próg zamrożony przed testem, potem wynik względem progu |
| `/herold:decide` | gdy trzeba wybrać | zapis: robimy / sprawdzamy / odpuszczamy, a przy „robimy” plik przekazania |
| `/herold:buyer` | gdy ktoś już płaci albo myślisz o sprzedaży firmy | jakie firmy mogłyby przejąć produkt, co je odstraszy, co załatwić teraz; bez wyceny |

Zwykła droga: `review` → `market` → `focus` → `test` → rozmowy (prowadzisz Ty) → `test` z notatkami → `decide` →
budowa → po dacie sprawdzenia znowu `review`. `review` sam wskazuje następne polecenie.

## Zasady

- Fakt ma źródło i datę ważności. Domysł jest oznaczony jako domysł.
- Próg testu ustalasz przed testem. Miernik wdrożenia ustalasz przed wdrożeniem.
- Decydujesz Ty. Herold z nikim się nie kontaktuje i niczego nie publikuje.
- Wszystko zapisuje w folderze `product/` projektu. Notatki z danymi osób idą do `product/private/`, którego Git nie
  widzi. W `product/` jest Twoja strategia: zastanów się, zanim dodasz go do publicznego repozytorium.
- Herold nie ma telemetrii: nie zbiera ani nie wysyła danych o użyciu. Działa wewnątrz Claude Code, więc to, co czyta
  Claude, jest przetwarzane jak w każdej sesji Claude Code. `market` i `buyer` szukają w internecie przez Claude Code.

## Instalacja

### Wymagania

- [Claude Code](https://code.claude.com/docs/en/setup): macOS 13+, Windows 10 (1809) lub nowszy, Ubuntu 20.04+,
  Debian 10+ albo Alpine 3.19+.
- Git, do pobrania wtyczki z GitHuba.
- [uv](https://docs.astral.sh/uv/getting-started/installation/), którym działa skrypt Herolda. Domyślnie uv sam pobiera
  Pythona (potrzebny 3.11 lub nowszy), jeśli go nie masz.

Instalacja uv w Windows:

```powershell
winget install --id=astral-sh.uv -e
```

w macOS:

```shell
brew install uv
```

w Linuksie (działa też w macOS):

```shell
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Herolda sprawdzono tylko na Windows 11. Na macOS i Linuksie nie był uruchamiany.

### Wtyczka

W folderze projektu:

```shell
claude plugin marketplace add arturfurmanczyk/herold --scope local
```

```shell
claude plugin install herold@herold --scope local
```

`--scope local` włącza Herolda tylko w tym projekcie i tylko dla Ciebie.

## Pierwsze kroki

1. Uruchom nową sesję Claude Code w folderze projektu. Pomagają notatki o produkcie (README, plan, zapiski z rozmów);
   Herold je czyta i pyta tylko o to, czego brakuje.
2. Wpisz `/herold:review`. Gdy Claude Code zapyta, pozwól uruchomić skrypt Herolda.
3. Przeczytaj odpowiedź. Pierwsze uruchomienie tworzy `product/state.md` (gdzie jesteś) i `product/claims.md` (co
   twierdzisz i skąd to wiesz).
4. Zrób jeden następny krok, który proponuje.

## Aktualizacja

```shell
claude plugin marketplace update herold
```

```shell
claude plugin update herold@herold --scope local
```

Potem uruchom nową sesję. Co się zmieniło: [CHANGELOG.md](CHANGELOG.md).

## Usunięcie

```shell
claude plugin uninstall herold@herold --scope local
```

```shell
claude plugin marketplace remove herold --scope local
```

Folder `product/` zostaje. Jeśli go nie potrzebujesz, usuń go samodzielnie.

## Zgłaszanie problemów

Załóż [zgłoszenie](https://github.com/arturfurmanczyk/herold/issues). Podaj wersję (`claude plugin list`), system,
wpisane polecenie, co się stało i czego się spodziewałeś lub spodziewałaś. Przed wklejeniem usuń dane osobowe i
poufne.

## Współpraca z Zavishą

Herold działa samodzielnie. Po decyzji „robimy” tworzy plik przekazania (`.md` i `.docx`) z problemem, celem i
dowodami. [Zavisha](https://github.com/arturfurmanczyk/zavisha), framework do analizy biznesowej, może zaimportować go
jako źródło. Potem `review` pokazuje przy każdym przekazaniu, czy Zavisha je zaimportowała i opisała, ale tylko wtedy,
gdy dowodzi tego plik w projekcie. Sama Zavisha jeszcze nie czyta folderu `product/`. Bez Zavishy plik `.md` wystarczy jako opis zadania.

## Praca nad Heroldem

Testy, przypadki dla skilli i zasady zmian: [CONTRIBUTING.md](CONTRIBUTING.md).

## Licencja

[MIT](LICENSE): każdy może używać, zmieniać i sprzedawać, jeśli zachowa informację o autorze. Przejęte metody i ich
licencje: [THIRD_PARTY.md](plugins/herold/THIRD_PARTY.md).
