# The conversation

What was typed and what Herold answered, unedited, in Polish. Model: Sonnet, plugin version 0.2.2, run on 2026-12-24 with web search and fetch switched off. The replies to Herold's two questions were typed for the invented owner.

## `/herold:review`

**Odbiorek, etap: sprawdzanie problemu.** Jest prototyp i jeden opisany przypadek straty, ale nikt z zewnątrz produktu nie używa. To pierwszy przegląd.

**Cel:** do końca marca 2027 pięć piekarni płaci co miesiąc (`notatki/plan.md`).

**Plan a wykonanie:** z zewnątrz używa 0, płaci 0 (`README.md`, stan na 2026-12-18).

| Co miało być | Termin | Co jest |
|---|---|---|
| Prototyp: formularz i lista na rano | 31.10 | według README działa na komputerze autora; nie uruchamiałem go, nie wiadomo, czy był na czas |
| Trzy piekarnie testują za darmo | 15.11 | żadna |
| Pierwsza piekarnia płaci 79 zł | 15.12 | nikt |

Do końca marca zostało 97 dni. Pięć płacących z około dwunastu piekarni, do których można pójść, to mniej więcej cztery na dziesięć.

**Co mówią rozmowy:**
- **R2** opisał konkretny przypadek: 14 wyrzuconych bochenków, a tydzień wcześniej brak towaru o 11:00.
- **R3** nie widzi kłopotu w odkładaniu pieczywa na telefon.
- **R1** mówi, że by używała. To deklaracja, nie dowód.

Największa niewiadoma to, czy problem „ile upiec na jutro” jest dość częsty i kosztowny, żeby piekarnia coś zmieniła. Zaraz za nią: czy klienci będą zamawiać dzień wcześniej. Bez tego lista na rano nie pokaże, ile upiec.

**Przeczytane:** `README.md`, `notatki/` (plan i rozmowy). Nic nie zostało pominięte.

**Zapisane:** `product/state.md` i `product/claims.md`; kontrola nie zgłasza błędów. Folder nie jest repozytorium Git, więc dziś nie jest tu publiczny. Jeśli trafi do publicznego repozytorium, wyklucz z niego `product/`, bo zawiera strategię.

**Następny krok:** zaplanować przez `/herold:test` test problemu z właścicielami piekarni, z progiem ustalonym przed rozmowami, zaczynając od powrotu do R2. Mogę przygotować scenariusz rozmowy o tym, co faktycznie działo się w ostatnich tygodniach; rozmowy prowadzisz Ty.

## `/herold:focus`

Proponuję zacząć od **piekarni w Twojej dzielnicy, w których właściciel sam decyduje o wypieku i odczuł już resztki albo braki**. To zakład oparty na jednej nieformalnej rozmowie, nie wynik. Nic jeszcze nie zapisuję.

| Grupa | Jak często | Co to kosztuje | Kto decyduje | Jak dotrzeć | Ocena |
|---|---|---|---|---|---|
| Piekarnie z resztkami lub brakami, zamówienia z telefonu w zeszycie | brak danych | R2 mówi o 14 wyrzuconych bochenkach, a innego dnia o dwóch osobach, które wyszły z niczym | właściciel (hipoteza) | R2 i około 12 piekarni w dzielnicy; ile z nich tu pasuje: brak danych | **pierwsza**: jedyny opisany koszt i możesz tam pójść |
| Piekarnie, dla których odkładanie na telefon nie jest kłopotem | brak danych | R3: dla niej to nie kłopot | właściciel (hipoteza) | te same wizyty | **nie teraz**: nie widać powodu do zmiany |
| Kawiarnie zamawiające co rano to samo | codziennie (z definicji grupy) | brak danych | brak danych | nie znasz właścicieli | **nie teraz**: brak dostępu |

**Obietnica:** „Właściciel osiedlowej piekarni, zanim zacznie wypiek, widzi w jednym miejscu, ile czego klienci zamówili na jutro”.

Celowo nie obiecuję mniej wyrzucanego chleba. Lista pokazuje tylko zamówienia, a nie to, co kupią ludzie z ulicy. Do sprawdzenia jest też pora: README mówi o liście „rano”, a jeśli piecze się w nocy, to może być za późno.

| Koszyk | Funkcja | Dlaczego |
|---|---|---|
| Potrzebne do testu | nic nowego | następny test to rozmowy |
| Po dowodzie | formularz i lista dostępne przez internet (prototyp już jest u Ciebie) | gdy piekarnie opiszą częsty i kosztowny kłopot |
| Po dowodzie | godzina zamknięcia zamówień | gdy rozmowy pokażą, kiedy zapada decyzja o wypieku |
| Po dowodzie | płatność z góry | gdy w próbie klienci nie będą odbierać zamówień |
| Odłożone | przypomnienia SMS, program lojalnościowy, statystyki | nie pomagają sprawdzić, czy ktoś tego chce i zapłaci |
| Odłożone | widok dla kawiarni | służy innej grupie |

**Czego nie wiemy**
- Czy kłopot zdarza się regularnie (CLM-008). To najbardziej ryzykowne założenie.
- Czy klienci będą zamawiać dzień wcześniej (CLM-009) i czy piekarnia zapłaci 79 zł (CLM-010).
- Jak wypada to na tle konkurencji. Nie ma jeszcze `market.md`.

**Czy przyjmujesz tę pierwszą grupę i obietnicę?** Możesz też je zmienić. Po Twoim „tak” zapiszę `product/focus.md` i założenia w rejestrze. Następnym krokiem będzie `/herold:test`, zaczynając od powrotu do R2.

## `Tak, przyjmuję tę pierwszą grupę i obietnicę.`

Zapisane w `product/focus.md`, `claims.md` i `state.md`. Kontrola `check` nie zgłosiła błędów ani ostrzeżeń, odnotowała tylko, że nie ma jeszcze `market.md`, `buyer.md` i `decisions.md`.

**Pierwsza grupa:** piekarnie w Twojej dzielnicy, w których właściciel sam decyduje o wypieku, odczuł już resztki albo braki i zapisuje zamówienia z telefonu ręcznie.

**Obietnica:** „Właściciel osiedlowej piekarni, zanim zacznie wypiek, widzi w jednym miejscu, ile czego klienci zamówili na jutro”.

**Do testu:** nic nowego nie budujesz. Wystarczą rozmowy.

**Najbardziej ryzykowne założenie (CLM-008):** te piekarnie regularnie tracą na tym, że nie wiedzą, ile upiec. Na razie mamy jeden przypadek, opowiedziany przez R2.

**Następny krok:** `/herold:test` na CLM-008, z progiem ustalonym przed rozmowami, zaczynając od powrotu do R2. W rozmowie warto też zapytać, o której zapada decyzja o wypieku i jaka część sprzedaży jest zamawiana wcześniej. Od tego zależy, czy obietnica w ogóle może pomóc.

## `/herold:test`

Przygotowałem szkic testu **TST-001**. **Nie jest jeszcze zamrożony**, czekam na Twoją zgodę na próg.

**Co sprawdzamy:** CLM-008, czyli czy właściciele małych piekarni regularnie tracą na tym, że nie wiedzą, ile upiec. Jeśli to nieprawda, formularz, lista i cena 79 zł nie mają na czym stać. Dziś masz o tym jeden opisany przypadek (R2).

**Jak:** rozmowy o tym, co się ostatnio zdarzyło, bez pokazywania Odbiorka. To tani sposób i może dać dowód najwyżej na poziomie 2: opisany przypadek z kosztem.

**Proponowany próg:**
- **Hipoteza:** CLM-008
- **Kogo pytamy:** 8 właścicieli piekarni z Twojej dzielnicy, po jednej osobie na piekarnię; bez sprzedawców, rodziny i znajomych
- **Próg:** co najmniej 4 z 8 opisze dzień z ostatnich 14 dni, gdy pieczywo zostało albo go zabrakło, poda koszt (sztuki, złote lub klienci) i wskaże jeszcze co najmniej jeden taki dzień z ostatnich 4 tygodni
- **Termin:** 2027-01-31

**Co z tego wyniknie:**
- **Zaliczony:** kłopot się powtarza u co najmniej połowy pytanych. Następny byłby test, czy lista zamówień pomaga zdecydować o wypieku (CLM-011).
- **Niezaliczony:** w tej grupie kłopot nie jest dość częsty. Wtedy nie warto dalej budować bez zmiany grupy albo pomysłu.
- **Nierozstrzygnięty:** do terminu uda się porozmawiać ze zbyt małą liczbą osób. Potrzebujesz 8 z około 12 piekarni, więc to realne ryzyko.

Rozmowy zacząłbym od 7 stycznia, po świętach. Możesz wrócić do R1 i R2, ale liczy się tylko nowa rozmowa; te z października są tłem.

Zaproszenie, scenariusz i kartę notatki masz w `product/tests/2026-12-24-czy-piekarnie-traca-na-zgadywaniu.md`. Przed pierwszą rozmową trzeba wyjaśnić, jak możesz zapisywać dane rozmówców (sprawa otwarta).

**Czy przyjmujesz ten próg (4 z 8) i termin 2027-01-31?** Po wyraźnym „tak” zamrożę test i od tej chwili nie będzie można ich zmienić. Jeśli wolisz inne liczby, podaj je teraz.

## `Tak, przyjmuję próg 4 z 8 i termin 2027-01-31. Zamroź test.`

Test **TST-001 jest zamrożony** (2026-12-24). `check` nie zgłasza błędów ani ostrzeżeń.

- **Próg:** co najmniej 4 z 8 właścicieli opisze niedawny dzień z resztkami lub brakami, z kosztem i jeszcze jednym takim dniem, tak jak zapisano w pliku.
- **Termin:** 2027-01-31.

Hipotezy, grupy pytanych, progu ani terminu nie można już zmienić w tym teście. Każda zmiana oznacza nowy test. W `product/state.md` zaktualizowałem następny krok.

**Następny krok:** przed pierwszą rozmową wyjaśnij, jak możesz zapisywać dane rozmówców. Potem spisz piekarnie w dzielnicy i od 7 stycznia zacznij rozmowy według scenariusza z pliku testu.

Po rozmowach uruchom `/herold:test` i podaj notatki, a porównam je z progiem. Notatki z nazwiskami, nazwami piekarni lub kontaktami trzymaj w `product/private/`.
