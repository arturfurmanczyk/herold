# Changelog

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
