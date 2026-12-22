# Copywriting: skill do Claude Code

Skill, którego używam do pisania tekstów po polsku i angielsku: postów, maili, ofert, artykułów, opisów rolek i stron. Claude pisze szkic według katalogu wzorców zdradzających AI, przepuszcza go przez humanizer, usuwa niewidoczne znaki i na końcu sprawdza tekst z 18-punktową checklistą.

## Instalacja

Wklej do Claude Code:

> Zainstaluj mi globalnie skill z https://github.com/prezesov/copywriting-skill do katalogu ~/.claude/skills/copywriting. Najpierw przejrzyj pliki. Jeśli taki katalog już istnieje, nie nadpisuj go i zapytaj mnie, co zrobić.

Albo zrób to ręcznie na Macu lub Linuksie:

```bash
git clone https://github.com/prezesov/copywriting-skill.git ~/.claude/skills/copywriting
```

Potem uruchom nową sesję Claude Code. Skrypt czyszczący potrzebuje Pythona 3, bez dodatkowych paczek i kluczy API.

## Użycie

Napisz na przykład:

> /copywriting Napisz post na LinkedIn o tym, jak skróciłem przygotowanie oferty. Fakty: [wklej swoje]. Mój styl: [wklej 2-3 swoje teksty].

Bez Twoich faktów skill nie doda liczb ani opinii. Próbka stylu pomaga zachować Twój sposób pisania.

## Co jest w środku

- `SKILL.md`: zasady, wzorce z przykładami źle/dobrze i checklista
- `references/humanizer.md`: skill [blader/humanizer](https://github.com/blader/humanizer), autor Siqi Chen, licencja MIT
- `scripts/strip-watermarks.py`: czyszczenie niewidocznych znaków i pauz, obok testy

## Aktualizacja

```bash
git -C ~/.claude/skills/copywriting pull
```
