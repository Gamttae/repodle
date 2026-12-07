# repodle

A daily Wordle for your repo. The only legal guesses, and the answers, are the 5-letter words that appear in the repo's own commit messages (subjects and bodies). Every repo plays a different game, and a repo with a boring history makes for a rough Tuesday.

Python 3.11+, standard library only, works offline, needs `git` on PATH.

Real run on a full clone of psf/requests (HEAD `76dfda3d`, 631 words in the pool):

```
$ python3 scripts/repodle.py . --no-prompt --share --date 2026-12-07 --guess about --guess merge --guess makes
repodle 2026-12-07: guess the 5-letter word from this repo's commit messages (631 words in the pool).
(A) B  O  U  T
[M](E) R  G  E
[M][A][K][E][S]
Solved in 3 of 6.
repodle 2026-12-07 3/6
🟨⬛⬛⬛⬛
🟩🟨⬛⬛⬛
🟩🟩🟩🟩🟩
```

Interactive play shows a `guess 1/6> ` prompt before each guess. `[X]` is the right letter in the right place, `(X)` is a letter that is in the word elsewhere. Colors are used instead when the terminal is a TTY. If all six tries are used, the game is lost and shows six rows and `X/6`. Quitting earlier (for example `--no-prompt` with fewer guesses) shows only the rows played and also `X/6`.

If you run out of tries, the answer is shown with the first commit that used it.

## Options

| Option | Meaning |
| --- | --- |
| `repo` | repo path, default `.` |
| `--len N` | word length, default 5 |
| `--date YYYY-MM-DD` | puzzle date, default today (UTC) |
| `--rev REV` | only use history up to `REV` |
| `--guess W` | preset guess, repeatable |
| `--no-prompt` | do not read stdin after preset guesses |
| `--share` | print the emoji grid |
| `--min-words N` | minimum pool size, default 30 |

Exit code 2 for a missing repo or a pool that is too small (try `--len 4` or `--len 6`).

## How the daily word is chosen

`sha256(root commit hash + date)` picks an index into the sorted word pool. No network, no server, no state.

Caveat: two people only get the same word if their pools match. A new commit can add words and shift the index. To play together, pin the history with `--rev <commit>`. Shallow clones have a smaller pool and print a warning.

Scoring follows the usual Wordle rule for repeated letters: greens first, then yellows up to the number of that letter left in the answer. Tests cover this.

## Prior art

I searched GitHub and the web on 2026-12-07 for a Wordle that uses a repo's commit vocabulary and found none. Related, but different: `gauthordle` (guess the author), `jsomers/git-game` ("the git committer guessing game") and many generic terminal Wordle clones with fixed dictionaries. I may have missed one.

## Tests

```
python3 -m unittest discover -s tests
```

MIT licensed.
