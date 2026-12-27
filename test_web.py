import re, unittest
from itertools import product
from core.advanced import Policy, patterns
from web.app import handle

class T(unittest.TestCase):
    def test_automaton_vs_brute(self):
        cl = ["abc", "12"]
        for req in ([], [0], [0, 1]):
            for r in (0, 1, 2):
                for ban in ("", "a", "ab", "aa1"):
                    p = Policy(req, r, ban, cl)
                    for n in range(6):
                        good = [w for w in map("".join, product("abc12", repeat=n))
                                if all(set(cl[i]) & set(w) for i in req)
                                and not (ban and ban in w)
                                and not (r and re.search(r"(.)\1{%d}" % r, w))]
                        self.assertEqual(p.count(n, n), len(good), (req, r, ban, n))
                        if good:
                            self.assertIn(p.sample(n, n), good)
    def test_patterns(self):
        self.assertEqual(sum(patterns()[3:]), 389112)
    def test_api(self):
        d = {"min": 8, "max": 8, "r": 0, "ban": "", "speed": "100000000000",
             "required": ["lower", "upper", "digit", "symbol"]}
        self.assertEqual(handle("/api/count", d)["count"], "3025989069143040")
        with self.assertRaises(ValueError):
            handle("/api/count", {**d, "min": 9})

if __name__ == "__main__":
    unittest.main()
