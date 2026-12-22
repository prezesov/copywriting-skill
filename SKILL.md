---
name: copywriting
description: "Pisanie i redakcja tekstów po polsku i angielsku, żeby brzmiały jak napisane przez człowieka: reguły anti-slop, humanizer i usuwanie niewidocznych znaków. Używaj zawsze, gdy piszesz lub redagujesz artykuły, wpisy blogowe, maile, oferty, posty social media, opisy rolek i karuzel, landing pages albo dowolny tekst kierowany na zewnątrz. Trigger whenever writing or editing articles, blog posts, emails, offers, social posts, landing copy, or any outward-facing text."
---

# Copywriting: anti-slop, humanizer i czyszczenie znaków w jednym narzędziu

Teksty użytkowe i marketingowe po polsku i angielsku. Ty piszesz szkic, a program `scripts/copywriting.py` wykrywa styl AI, przepisuje tekst humanizerem w osobnej sesji Claude, usuwa niewidoczne znaki i pilnuje, żeby nie zmieniły się liczby, adresy URL i e-maile.

"Autor" oznacza niżej osobę, dla której piszesz.

## Zasady naczelne (obowiązują zawsze)

1. **Zero zmyślonych faktów.** Redakcja ani humanizacja nie może dodać żadnej liczby, nazwy, daty, cytatu, nazwiska klienta ani źródła, których nie ma w materiale wejściowym lub od autora. Jeśli zdanie potrzebuje konkretu, dopytaj albo napisz prostą wersję bez niego.
2. **Nie wyjaławiaj tekstu.** Usunięcie naleciałości AI to połowa roboty. Tekst bez głosu wygląda równie sztucznie jak tekst pełen frazesów. Jeśli masz próbkę stylu autora, zachowaj jej rytm i słownictwo.
3. **Prosty, ludzki język i zmienny rytm zdań.** Pisz tak, jak mówią ludzie. Przeplataj krótsze zdania z dłuższymi, stawiaj konkret przed przymiotnikiem.
4. **Absolutny zakaz pauz i półpauz.** Nigdy nie używaj pauzy (em-dash, `U+2014`) ani półpauzy (en-dash, `U+2013`) w żadnym tekście, mailu, ofercie, poście, artykule ani kodzie. Zastępuj je przecinkiem, kropką, dwukropkiem, nawiasem lub zwykłym łącznikiem ASCII (`-`).
5. **Zawsze uruchamiaj narzędzie.** Nie zastępuj `copywriting.py run` własną parafrazą. Oddajesz dokładnie to, co zwrócił program, plus ewentualne poprawki z kroku 3, po których znów puszczasz `check`.

---

## Jak pracować

Program leży w katalogu tego skilla: `scripts/copywriting.py`. Przy instalacji globalnej to `~/.claude/skills/copywriting/scripts/copywriting.py`. Na Windowsie zamiast `python3` użyj `python` albo `py`.

### Krok 1: Szkic
Przeczytaj `references/anti-slop.md` i napisz szkic do pliku, np. `szkic.txt`. Jeśli autor dał próbkę swoich tekstów, zapisz ją do `styl.txt`.

### Krok 2: Pełny przebieg

```bash
python3 ~/.claude/skills/copywriting/scripts/copywriting.py run szkic.txt -o gotowe.txt --voice styl.txt
```

Pomiń `--voice`, gdy nie ma próbki. Krótki tekst zajmuje zwykle do minuty. Program sam kończy po 540 s, więc ustaw dla polecenia limit czasu 600000 ms.

Kody wyjścia:
- `0`: gotowe, tekst jest w pliku wynikowym. Raport na `stderr` może wymieniać wzorce do ręcznej oceny.
- `2`: złe argumenty albo problem z plikiem.
- `3`: humanizer się nie uruchomił. Nie oddawaj szkicu jako gotowego tekstu, pokaż autorowi dokładny błąd.
- `4`: po przepisaniu zmieniła się liczba, URL, e-mail albo pole `[UZUPEŁNIJ: ...]`. Plik wynikowy nie powstał. Popraw szkic i uruchom ponownie.

### Krok 3: Kontrola

```bash
python3 ~/.claude/skills/copywriting/scripts/copywriting.py check gotowe.txt --source szkic.txt
```

Program porównuje liczby, URL-e i e-maile. Nazwiska, nazwy, cytaty i sens zdań porównaj ze szkicem samodzielnie. Potem przejdź checklistę na końcu tego pliku. Trafienia wykrywacza są podpowiedzią: popraw prawdziwe problemy, a uzasadnione użycie zostaw.

### Pozostałe polecenia

- `lint PLIK`: lista zwrotów i układów typowych dla AI, z numerem linii i podpowiedzią (`--json` dla skryptów)
- `humanize PLIK -o WYNIK`: to samo co `run`
- `clean PLIK -o WYNIK`: tylko niewidoczne znaki i pauzy, bez Claude
- `doctor`: sprawdza, czy wszystko jest zainstalowane (`--live` robi też próbne przepisanie)

Humanizer korzysta z zalogowanego Claude Code i zużywa jego limity. Domyślny model to `opus`, inny wybierzesz przez `--model sonnet`.

---

## Checklista końcowa (18 punktów)

Przed oddaniem tekstu sprawdź każdy punkt:

- [ ] 1. Zero zmyślonych liczb, opinii, nazwisk, dat i źródeł; wszystko pochodzi z materiału lub ma jawny placeholder.
- [ ] 2. Usunięte puste słownictwo AI (odblokuj, kompleksowy, przełomowy, bezproblemowy, krajobraz, podróż itp.).
- [ ] 3. Zero pauz (`U+2014`), półpauz (`U+2013`), pauz cyfrowych (`U+2012`), kresek poziomych (`U+2015`) i podwójnych myślników `--` w prozie.
- [ ] 4. Cudzysłowy użyte tylko tam, gdzie niosą znaczenie (cytat, dialog, tytuł), bez nadmiaru cudzysłowów "dystansujących".
- [ ] 5. Brak całych fraz i zdań pisanych WIELKIMI LITERAMI dla sztucznego nacisku.
- [ ] 6. Zdania mają prawdziwego wykonawcę: brak zbędnej strony biernej bez podmiotu i brak nieożywionych podmiotów z ludzkimi czasownikami ("dashboard rozumie").
- [ ] 7. CTA (jeśli występuje) nazywa konkretną akcję, nie jest pustym szablonem.
- [ ] 8. Brak rytmicznych klisz AI: wymuszonej reguły trzech, paralelizmu przeczącego ("nie tylko X, ale Y"), teatralnego staccato, teatralnych puent, gotowych aforyzmów i fałszywych zakresów "od X do Y".
- [ ] 9. Brak sztucznego napięcia: opóźnionych podmiotów, teatralnych ujawnień ("Efekt?"), pytań z własną odpowiedzią i wymyślonych scenek "Wyobraź sobie".
- [ ] 10. Brak imiesłowowych dopowiedzeń oceniających ("zapewniając spokój ducha"), puent na końcu każdego akapitu i echa podsumowującego ("Podsumowując,").
- [ ] 11. Brak otwarć i zamknięć z chatbota, udawanej bliskości ("Każdy z nas tam był"), zamiatania widowni, chochołów, pustych zastrzeżeń i wzmianek o odcięciu wiedzy.
- [ ] 12. Brak konwencji prezentacji sprzedażowej: stosów anaforycznych, telezakupowych przejść ("Ale to nie wszystko") i wykrzykników w neutralnych zdaniach.
- [ ] 13. Proste czasowniki ("jest / ma" zamiast "służy jako / szczyci się"), brak rzeczownikowania ("przeprowadzić analizę") i brak mglistych kwantyfikatorów ("szeroki wachlarz").
- [ ] 14. Nagłówki nazywają treść (bez "Metafora: temat" i bez szablonowych "Wprowadzenie / Kluczowe wnioski / Podsumowanie"), argumenty są prozą a nie listą, brak postów jedno zdanie na linijkę.
- [ ] 15. Brak pustych otwarć o "dzisiejszym szybkim świecie".
- [ ] 16. Elementy list pisane normalną wielkością liter (sentence case), nie Każde Słowo Wielką Literą, i bez dekoracyjnych emoji w nagłówkach.
- [ ] 17. Tekst przeszedł przez `copywriting.py run`, a `copywriting.py check` kończy się kodem `0`, albo każde pozostałe trafienie zostało świadomie ocenione i zostawione.
- [ ] 18. Tekst ma realny głos i przeczytany na głos brzmi jak napisany przez człowieka, a nie jak wygładzony szablon.
