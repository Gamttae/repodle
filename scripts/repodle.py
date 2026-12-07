#!/usr/bin/env python3
"""repodle: a daily word game where the dictionary is your repo's own commit messages. Standard library only."""
import argparse, datetime, hashlib, re, subprocess, sys

MAX_TRIES = 6
WORD_RE = re.compile(r"[A-Za-z]+")
CORRECT, PRESENT, ABSENT = "G", "Y", "B"
EMOJI = {CORRECT: "\U0001F7E9", PRESENT: "\U0001F7E8", ABSENT: "\u2B1B"}
ANSI = {CORRECT: "\033[30;42m", PRESENT: "\033[30;43m", ABSENT: "\033[37;100m"}


def git(repo, *args):
    p = subprocess.run(["git", "-C", repo] + list(args), capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode != 0:
        raise RuntimeError("git %s failed: %s" % (" ".join(args), p.stderr.strip() or "not a git repository?"))
    return p.stdout


def read_commits(repo, rev="HEAD"):
    """Return [(short_hash, subject, body)] for every commit reachable from rev."""
    out = git(repo, "log", rev, "--format=%h%x1f%s%x1f%b%x1e")
    commits = []
    for rec in out.split("\x1e"):
        rec = rec.strip("\n")
        if not rec:
            continue
        parts = rec.split("\x1f")
        parts += [""] * (3 - len(parts))
        commits.append((parts[0], parts[1], parts[2]))
    return commits


def vocabulary(commits, length):
    """Map word -> first commit (short_hash, subject) that used it, for lowercase words of exactly `length` letters."""
    vocab = {}
    for h, subject, body in reversed(commits):  # git log is newest first; oldest use wins
        for w in WORD_RE.findall(subject + " " + body):
            w = w.lower()
            if len(w) == length and w.isascii() and w not in vocab:
                vocab[w] = (h, subject)
    return vocab


def root_commit(repo, rev="HEAD"):
    roots = git(repo, "rev-list", "--max-parents=0", rev).split()
    return sorted(roots)[0] if roots else ""


def pick_answer(words, root, day):
    """Deterministic daily word: same repo root + same date + same vocabulary gives the same word."""
    ordered = sorted(words)
    digest = hashlib.sha256(("%s|%s" % (root, day)).encode()).digest()
    return ordered[int.from_bytes(digest[:8], "big") % len(ordered)]


def score(guess, answer):
    """Wordle scoring with correct handling of repeated letters. Returns a string of G/Y/B."""
    res = [ABSENT] * len(guess)
    left = {}
    for g, a in zip(guess, answer):
        if g != a:
            left[a] = left.get(a, 0) + 1
    for i, (g, a) in enumerate(zip(guess, answer)):
        if g == a:
            res[i] = CORRECT
    for i, g in enumerate(guess):
        if res[i] == ABSENT and left.get(g, 0) > 0:
            res[i] = PRESENT
            left[g] -= 1
    return "".join(res)


def render(guess, marks, color):
    if color:
        return "".join("%s %s \033[0m" % (ANSI[m], c.upper()) for c, m in zip(guess, marks))
    sym = {CORRECT: "[%s]", PRESENT: "(%s)", ABSENT: " %s "}
    return "".join(sym[m] % c.upper() for c, m in zip(guess, marks))


def share_text(day, rows, won):
    head = "repodle %s %s/%d" % (day, str(len(rows)) if won else "X", MAX_TRIES)
    return head + "\n" + "\n".join("".join(EMOJI[m] for m in r) for r in rows)


def check_guess(guess, vocab, length):
    guess = guess.strip().lower()
    if len(guess) != length or not guess.isalpha():
        return None, "need a %d-letter word" % length
    if guess not in vocab:
        return None, "'%s' never appears in this repo's commit messages" % guess
    return guess, None


def play(answer, vocab, length, guesses, day, out=print, color=False, ask=None):
    """Run a game. `guesses` is a list of preset guesses; `ask` is called for more when it runs out. Returns (won, rows)."""
    rows, queue = [], list(guesses)
    while len(rows) < MAX_TRIES:
        if queue:
            raw = queue.pop(0)
        elif ask is not None:
            raw = ask(len(rows) + 1)
            if raw is None:
                break
        else:
            break
        guess, err = check_guess(raw, vocab, length)
        if err:
            out(err)
            continue
        marks = score(guess, answer)
        rows.append(marks)
        out(render(guess, marks, color))
        if guess == answer:
            out("Solved in %d of %d." % (len(rows), MAX_TRIES))
            return True, rows
    if len(rows) >= MAX_TRIES:
        h, subject = vocab[answer]
        out("Out of tries. The word was %s, first used in %s: %s" % (answer.upper(), h, subject))
    return False, rows


def main(argv=None):
    p = argparse.ArgumentParser(description="Wordle where the dictionary is your repo's commit messages")
    p.add_argument("repo", nargs="?", default=".")
    p.add_argument("--len", type=int, default=5, dest="length", help="word length (default 5)")
    p.add_argument("--date", help="puzzle date YYYY-MM-DD (default today, UTC)")
    p.add_argument("--rev", default="HEAD", help="only use history up to this revision (pin it so teammates match)")
    p.add_argument("--guess", action="append", default=[], help="preset guess; repeat for several (no prompt for the rest if used with --no-prompt)")
    p.add_argument("--no-prompt", action="store_true")
    p.add_argument("--share", action="store_true", help="print the emoji grid at the end")
    p.add_argument("--min-words", type=int, default=30)
    a = p.parse_args(argv)
    day = a.date or datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
    try:
        datetime.date.fromisoformat(day)
        commits = read_commits(a.repo, a.rev)
        root = root_commit(a.repo, a.rev)
    except ValueError:
        print("error: --date must be YYYY-MM-DD", file=sys.stderr)
        return 2
    except RuntimeError as e:
        print("error: %s" % e, file=sys.stderr)
        return 2
    try:
        if git(a.repo, "rev-parse", "--is-shallow-repository").strip() == "true":
            print("note: shallow clone. The pool and the daily word differ from a full clone, so teammates will not match.", file=sys.stderr)
    except RuntimeError:
        pass
    vocab = vocabulary(commits, a.length)
    if len(vocab) < max(a.min_words, 1):
        print("error: only %d distinct %d-letter words in the commit messages (need %d). Try --len 4 or --len 6, or --min-words."
              % (len(vocab), a.length, max(a.min_words, 1)), file=sys.stderr)
        return 2
    answer = pick_answer(vocab, root, day)
    color = sys.stdout.isatty()
    print("repodle %s: guess the %d-letter word from this repo's commit messages (%d words in the pool)." % (day, a.length, len(vocab)))

    def ask(n):
        try:
            return input("guess %d/%d> " % (n, MAX_TRIES))
        except EOFError:
            return None

    won, rows = play(answer, vocab, a.length, a.guess, day, color=color, ask=None if a.no_prompt else ask)
    if a.share and rows:
        print(share_text(day, rows, won))
    return 0 if won else 1


def cli():
    sys.exit(main())


if __name__ == "__main__":
    cli()
