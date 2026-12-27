import unittest, time
from itertools import product
from core.counting import count_len, count_policy, entropy

def compositions(total, m):
    if m == 0:
        yield []; return
    for c in range(1, total + 1):
        for rest in compositions(total - c, m - 1):
            yield [c] + rest

def brute(sigma, req, l):
    classes, start = [], 0
    for c in req:
        classes.append(set(range(start, start + c))); start += c
    return sum(all(C.intersection(w) for C in classes)
               for w in product(range(sigma), repeat=l))

class T(unittest.TestCase):
    def test_brute_force(self):  # N1: |Σ|<=6, l<=7
        cases = 0
        for s in range(1, 7):
            for m in range(s + 1):
                for req in compositions(s, m):
                    for l in range(8):
                        self.assertEqual(count_len(s, req, l), brute(s, req, l)); cases += 1
        print("\nSố ca đối chiếu vét cạn:", cases)
    def test_hand_example(self):
        self.assertEqual(count_policy(3, [2, 1], 2, 3), 22)
    def test_speed_and_errors(self):
        t = time.perf_counter(); count_policy(94, [26, 26, 10, 32], 0, 128)
        self.assertLess(time.perf_counter() - t, 1)
        self.assertIsNone(entropy(0))
        with self.assertRaises(ValueError): count_len(3, [4], 2)

if __name__ == "__main__":
    unittest.main(verbosity=2)
