import io, os, subprocess, sys, tempfile, unittest
from contextlib import redirect_stdout, redirect_stderr
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import repodle as r

SUBJECTS = [
    "Initial commit of the garden", "Added tomato plants", "Fixed broken fences", "Update watering rules",
    "Trim hedges around gates", "Remove stones from field", "Added pepper plants", "Merge basil branch",
    "Fixed leaky water pipes", "Paint the wooden benches", "Build another greenhouse", "Clean the compost piles",
]


def make_repo(subjects=SUBJECTS, bodies=None):
    d = tempfile.mkdtemp()
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@e.x", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@e.x",
               GIT_AUTHOR_DATE="2026-01-01T00:00:00Z", GIT_COMMITTER_DATE="2026-01-01T00:00:00Z")
    run = lambda *a: subprocess.run(["git", "-C", d] + list(a), env=env, check=True, capture_output=True)
    run("init", "-q")
    for i, s in enumerate(subjects):
        with open(os.path.join(d, "f.txt"), "w") as fh:
            fh.write(str(i))
        run("add", ".")
        msg = s + (("\n\n" + bodies[i]) if bodies and i < len(bodies) else "")
        run("commit", "-q", "-m", msg)
    return d


class Score(unittest.TestCase):
    def test_all_correct(self):
        self.assertEqual(r.score("crane", "crane"), "GGGGG")

    def test_all_absent(self):
        self.assertEqual(r.score("fight", "crane"), "BBBBB")

    def test_present_and_correct(self):
        self.assertEqual(r.score("trace", "crane"), "BGGYG")

    def test_repeated_letter_guess_has_one_in_answer(self):
        # answer has one E; guess has two. Only one E may be marked, and a correct E wins over a misplaced one.
        self.assertEqual(r.score("eerie", "crane"), "BBYBG")
        self.assertEqual(r.score("geese", "crane"), "BBBBG")

    def test_repeated_letter_in_answer(self):
        # answer 'speed' has two E.
        self.assertEqual(r.score("erase", "speed"), "YBBYY")
        self.assertEqual(r.score("abbey", "keeps"), "BBBYB")

    def test_present_count_never_exceeds_answer(self):
        for g, a in (("llama", "hello"), ("lolly", "hello"), ("eerie", "geese")):
            m = r.score(g, a)
            for ch in set(g):
                marked = sum(1 for c, k in zip(g, m) if c == ch and k != "B")
                self.assertLessEqual(marked, a.count(ch), (g, a, m))


class Vocab(unittest.TestCase):
    def test_words_of_exact_length_from_subject_and_body(self):
        d = make_repo(["Added tomato plants"], ["Because gardens need water, trellis too"])
        v = r.vocabulary(r.read_commits(d), 5)
        self.assertIn("added", v)
        self.assertIn("water", v)
        self.assertNotIn("tomato", v)  # 6 letters
        self.assertNotIn("plants", v)
        self.assertNotIn("trellis", v)

    def test_first_use_is_remembered(self):
        d = make_repo(["Added plants", "Added plants again"])
        v = r.vocabulary(r.read_commits(d), 6)
        self.assertEqual(v["plants"][1], "Added plants")  # the oldest commit wins

    def test_ignores_digits_and_non_ascii(self):
        v = r.vocabulary([("h", "caf\u00e9 abc12 hello", "")], 5)
        self.assertEqual(list(v), ["hello"])


class Answer(unittest.TestCase):
    def test_deterministic_and_in_pool(self):
        words = ["alpha", "bravo", "cargo", "delta", "echoes"]
        a1 = r.pick_answer(words, "root1", "2026-12-07")
        a2 = r.pick_answer(list(reversed(words)), "root1", "2026-12-07")
        self.assertEqual(a1, a2)
        self.assertIn(a1, words)

    def test_changes_with_date_and_repo(self):
        words = ["w%04d" % i for i in range(500)]
        days = {r.pick_answer(words, "root", "2026-12-%02d" % d) for d in range(1, 29)}
        roots = {r.pick_answer(words, "root%d" % i, "2026-12-07") for i in range(28)}
        self.assertGreater(len(days), 15)
        self.assertGreater(len(roots), 15)


class Game(unittest.TestCase):
    vocab = {w: ("abc1234", "subject " + w) for w in ("crane", "trace", "slate", "eerie")}

    def run_game(self, guesses, answer="crane"):
        lines = []
        won, rows = r.play(answer, self.vocab, 5, guesses, "2026-12-07", out=lines.append)
        return won, rows, lines

    def test_win(self):
        won, rows, lines = self.run_game(["slate", "crane"])
        self.assertTrue(won)
        self.assertEqual(len(rows), 2)
        self.assertIn("Solved in 2 of 6.", lines)

    def test_unknown_and_wrong_length_do_not_use_a_try(self):
        won, rows, lines = self.run_game(["zzzzz", "abc", "crane"])
        self.assertTrue(won)
        self.assertEqual(len(rows), 1)
        self.assertTrue(any("never appears" in l for l in lines))
        self.assertTrue(any("5-letter" in l for l in lines))

    def test_lose_shows_the_commit(self):
        won, rows, lines = self.run_game(["slate"] * 6)
        self.assertFalse(won)
        self.assertEqual(len(rows), 6)
        self.assertIn("first used in abc1234: subject crane", lines[-1])

    def test_share_grid(self):
        text = r.share_text("2026-12-07", ["YBBBB", "GGGGG"], True)
        self.assertEqual(text.splitlines()[0], "repodle 2026-12-07 2/6")
        self.assertEqual(len(text.splitlines()), 3)
        self.assertTrue(r.share_text("2026-12-07", ["BBBBB"] * 6, False).startswith("repodle 2026-12-07 X/6"))

    def test_render_plain(self):
        self.assertEqual(r.render("crane", "GYBBB", False), "[C](R) A  N  E ")


class Cli(unittest.TestCase):
    def run_main(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = r.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_not_a_repo(self):
        code, _, err = self.run_main([tempfile.mkdtemp(), "--no-prompt"])
        self.assertEqual(code, 2)
        self.assertIn("error", err)

    def test_pool_too_small(self):
        d = make_repo(["one two", "three four"])
        code, _, err = self.run_main([d, "--no-prompt"])
        self.assertEqual(code, 2)
        self.assertIn("need 30", err)

    def test_empty_pool_with_zero_min_words_is_an_error_not_a_crash(self):
        d = make_repo(["a b c"])
        code, _, err = self.run_main([d, "--min-words", "0", "--no-prompt"])
        self.assertEqual(code, 2)
        self.assertIn("need 1", err)

    def test_shallow_warning_shown_even_when_pool_is_too_small(self):
        d = make_repo()
        c = tempfile.mkdtemp()
        subprocess.run(["git", "clone", "-q", "--depth", "1", "file://" + d, c + "/x"], check=True, capture_output=True)
        code, _, err = self.run_main([c + "/x", "--no-prompt"])
        self.assertEqual(code, 2)
        self.assertIn("shallow clone", err)

    def test_bad_date(self):
        d = make_repo()
        code, _, err = self.run_main([d, "--date", "yesterday", "--no-prompt"])
        self.assertEqual(code, 2)

    def test_full_game_against_real_repo(self):
        d = make_repo()
        vocab = r.vocabulary(r.read_commits(d), 5)
        answer = r.pick_answer(vocab, r.root_commit(d), "2026-12-07")
        code, out, _ = self.run_main([d, "--min-words", "5", "--date", "2026-12-07", "--no-prompt", "--share", "--guess", answer])
        self.assertEqual(code, 0)
        self.assertIn("Solved in 1 of 6.", out)
        self.assertIn("repodle 2026-12-07 1/6", out)

    def test_same_answer_in_a_clone(self):
        d = make_repo()
        c = tempfile.mkdtemp()
        subprocess.run(["git", "clone", "-q", d, c + "/x"], check=True, capture_output=True)
        a = [r.pick_answer(r.vocabulary(r.read_commits(p), 5), r.root_commit(p), "2026-12-07") for p in (d, c + "/x")]
        self.assertEqual(a[0], a[1])


if __name__ == "__main__":
    unittest.main()
