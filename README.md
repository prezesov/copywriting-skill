# Copywriting: anti-slop, humanizer i czyszczenie znaków w jednym narzędziu

Program i skill do Claude Code, którego używam do postów, maili, ofert, artykułów i opisów rolek. Działa po polsku i angielsku.

Jedno polecenie robi cały przebieg:

1. Wykrywacz szuka w szkicu zwrotów i układów typowych dla AI i podaje numery linii.
2. Humanizer przepisuje tekst w osobnej sesji Claude. Dostaje listę trafień, katalog wzorców i próbkę Twojego stylu.
3. Czyszczenie usuwa niewidoczne znaki i pauzy, a podmienione litery zamienia na właściwe.
4. Kontrola porównuje liczby, adresy URL i e-maile ze szkicem. Jeśli coś się zmieniło, program próbuje jeszcze raz, a potem przerywa i nie zapisuje wyniku.

## Instalacja

Wklej do Claude Code:

> Zainstaluj mi globalnie skill z https://github.com/prezesov/copywriting-skill do katalogu ~/.claude/skills/copywriting. Najpierw przejrzyj pliki. Jeśli taki katalog już istnieje, nie nadpisuj go i zapytaj mnie, co zrobić. Na końcu uruchom scripts/copywriting.py doctor --live i pokaż mi wynik.

Albo zrób to ręcznie na Macu lub Linuksie:

```bash
git clone https://github.com/prezesov/copywriting-skill.git ~/.claude/skills/copywriting
python3 ~/.claude/skills/copywriting/scripts/copywriting.py doctor --live
```

Potrzebujesz Pythona 3.9 lub nowszego i zalogowanego Claude Code. Osobny klucz API nie jest potrzebny. Humanizer zużywa limity Twojego konta Claude.

## Użycie w Claude Code

Uruchom nową sesję i napisz na przykład:

> /copywriting Napisz post na LinkedIn o tym, jak skróciłem przygotowanie oferty. Fakty: [wklej swoje]. Mój styl: [wklej 2-3 swoje teksty].

Claude napisze szkic, puści go przez program i odda gotowy tekst.

## Użycie w terminalu

```bash
cd ~/.claude/skills/copywriting/scripts
python3 copywriting.py run szkic.txt -o gotowe.txt --voice styl.txt
python3 copywriting.py lint szkic.txt
python3 copywriting.py clean szkic.txt -o czysty.txt
python3 copywriting.py check gotowe.txt --source szkic.txt
```

`lint`, `clean` i `check` działają lokalnie, bez Claude. Model zmienisz przez `--model sonnet`.

## Czego program nie zrobi

Nie sprawdzi, czy fakty w szkicu są prawdziwe, i nie porówna sam nazwisk ani cytatów. Trafienia wykrywacza to podpowiedzi i nie dowodzą, że tekst napisało AI. Program nie gwarantuje też wyniku w detektorach AI.

## Aktualizacja

```bash
git -C ~/.claude/skills/copywriting pull
```

## Autorzy

Reguły humanizera pochodzą z [blader/humanizer](https://github.com/blader/humanizer), autor Siqi Chen, licencja MIT (`references/humanizer-LICENSE`). Reszta repozytorium jest na licencji MIT z pliku `LICENSE`.
