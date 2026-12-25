# Changelog

## 0.4.1 (2026-12-24)

- The tool Giermek is now called Orshak. `progress` reads its runs from `.orshak/runs` and still reads the older ones from `.giermek/runs`.

## 0.4.0 (2026-12-24)

- Herold works in English and in Polish: templates, values, headings and script messages. A new project records its language in `product/state.md` (`language: en` or `pl`) and `new` takes `--language en|pl`.
- A project from an earlier version, without that field, stays Polish. Its files need no change and are never translated; `check` and `progress` print the same as in 0.3.0. The script reads both languages in any file.
- Without `state.md` the script takes the language from the headings of the existing files. A new project created by the script without `--language` is English; the skills always pass it.
- The answer is in the language you write in, also when the files are in the other one.
- After a bare command, before you have written anything, a new project takes the language of its own documents.
- Ten new cases (20-29), nine in English and one with Polish files and an English conversation.
- English example on an invented product: `examples/shedshare`.
- Tested on Python 3.11 (Linux) and 3.12 (Windows).

## 0.3.0 (2026-12-24)

- `review` pokazuje, co stało się z każdym przekazaniem: import do Zavishy, opis, budowa w Giermku, data sprawdzenia i wynik. Nowe polecenie skryptu `progress`; powiązanie jest podane tylko tam, gdzie dowodzi go zapis, inaczej „nie wiadomo”.
- `buyer` po próbie z prawdziwym internetem: dla każdego dostawcy osobno szuka, co ten dostawca sam kupił. Gdy sesja nie może sama czytać stron, strony czyta pomocnik, a wiersz jest oznaczony jako deklaracja.
- Wypowiedzi z rozmów mają datę rozmowy, a nie przeglądu, i tracą ważność po 180 dniach.
- Termin testu musi zgadzać się z terminami zapisanymi wcześniej w `focus` i hipotezach.
- README po angielsku i po polsku, przykład na zmyślonym produkcie, ikona, `CONTRIBUTING.md`.
- Cztery nowe przypadki (16-19).

## 0.2.2 (2026-12-24)

- `check` i `inventory` podają na końcu wersję Herolda, żeby problem znaleziony później dało się przypisać do wydania. Sam Herold nic nie wysyła i nie zbiera.

## 0.2.1 (2026-12-24)

- `buyer` po pierwszej próbie na prawdziwym projekcie: szuka też przejęć robionych przez dostawców produktu, sięga pięć lat wstecz, podaje datę transakcji, a nie artykułu, i sam otwiera stronę, którą czytał pomocnik.

## 0.2.0 (2026-12-24)

- Skill `buyer`: rodzaje kupujących, podobne przejęcia ze źródłem, co odstrasza i kiedy się tym zająć. Bez wyceny firmy.
- Powrót po wdrożeniu w `review`: wynik porównany z miernikiem ustalonym wcześniej, a „wygląda dobrze” nie jest wynikiem.
- `check` ostrzega o przekazaniu bez miernika lub daty i o wyniku bez oceny.
- Trzy nowe przypadki (13-15) i równoległe uruchamianie (`--jobs`).
- Po przeglądzie 45 odpowiedzi: cudze słowa podane jako cudze także w odpowiedzi, bez ocen prawnych, jednoznaczne daty i źródła w rejestrze.
- Próby na Sonnecie z 2026-12-24: pełna seria 45/45 przed tymi poprawkami; po nich 25 uruchomień (każdy przypadek raz, pięć zmienionych po trzy razy), 23 zaliczone od razu, a 2 po poprawieniu błędnych wzorców oceny.

## 0.1.0 (2026-12-23)

- Skille `review`, `market`, `focus`, `test`, `decide`.
- Skrypt `herold.py`: `inventory`, `new`, `freeze`, `check`, `handoff`.
- Dwanaście przypadków do sprawdzania skilli (w tym `focus`, zapis wyników testu i decyzja z przekazaniem).
