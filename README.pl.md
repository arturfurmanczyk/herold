# Herold for Product Managers

[English](README.md)

Narzędzie produktowe do Claude Code. Pomaga ustalić, czy warto coś budować, dla kogo i co najpierw, a potem sprawdzić to na ludziach. Działa samodzielnie albo przed [Zavishą](https://github.com/arturfurmanczyk/zavisha), frameworkiem do analizy biznesowej.

## Polecenia

| Polecenie | Kiedy | Co dostajesz |
|---|---|---|
| `/herold:review` | na początku i po każdej przerwie | gdzie produkt naprawdę jest, co się zestarzało, czy wdrożenie zadziałało, jeden następny krok |
| `/herold:market` | gdy nie wiesz, kto już to robi | konkurenci, ceny w jednej jednostce, ocena własnych przewag |
| `/herold:focus` | gdy masz kilka grup lub za dużo funkcji | jedna pierwsza grupa, obietnica, funkcje: teraz / po dowodzie / odłożyć |
| `/herold:test` | przed testem na ludziach i po nim | scenariusz, zaproszenie, zamrożony próg, potem wynik względem progu |
| `/herold:decide` | gdy trzeba wybrać | zapis: robimy / sprawdzamy / odpuszczamy, a przy „robimy” plik dla Zavishy |
| `/herold:buyer` | gdy ktoś już płaci albo myślisz o sprzedaży firmy | kto mógłby przejąć produkt, co go odstraszy, co załatwić teraz; bez wyceny |

Zwykle wystarczy `review`, bo samo wskazuje następne polecenie.

## Zwykła droga

`review` → `market` → `focus` → `test` → rozmowy (prowadzisz Ty) → `test` z notatkami → `decide` → budowa → po dacie sprawdzenia znowu `review`.

## Zasady

- Fakt ma źródło i datę ważności. Domysł jest oznaczony jako domysł.
- Próg testu ustalasz przed testem. Miernik wdrożenia ustalasz przed wdrożeniem.
- Decydujesz Ty. Herold z nikim się nie kontaktuje i niczego nie publikuje.
- Wszystko zapisuje w folderze `product/` projektu. Notatki z danymi osób idą do `product/private/`, którego Git nie widzi.
- Herold nie ma telemetrii: nie zbiera ani nie wysyła danych o użyciu. `market` i `buyer` szukają w internecie przez Claude Code.

## Włączenie w projekcie

W folderze projektu, raz, w terminalu:

```powershell
claude plugin marketplace add arturfurmanczyk/herold --scope local
```

```powershell
claude plugin install herold@herold --scope local
```

Potem uruchom sesję w tym projekcie od nowa. Potrzebny jest program [uv](https://docs.astral.sh/uv/).

## Współpraca z Zavishą

Po decyzji „robimy” Herold tworzy plik (`.md` i `.docx`) z problemem, celem i dowodami, który Zavisha importuje jako źródło. Na razie działa to tylko w tę stronę. Bez Zavishy sam plik `.md` wystarczy jako opis zadania.

## Praca nad Heroldem

Testy: `uv run python -m pytest -q`. Sprawdzanie skilli prawdziwym modelem: [evals/README.md](evals/README.md).

## Licencja

[MIT](LICENSE): każdy może używać, zmieniać i sprzedawać, jeśli zachowa informację o autorze. Przejęte metody i ich licencje: [THIRD_PARTY.md](plugins/herold/THIRD_PARTY.md).
