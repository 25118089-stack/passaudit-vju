"""Cây Trie và liên kết thất bại (Aho–Corasick) tự cài đặt.

Dùng để phát hiện đồng thời nhiều chuỗi cấm (kể cả chuỗi trùng nhau, chuỗi là
tiền tố / chuỗi con của nhau, ký tự ngoài bảng chữ cái mặc định).

Quy ước:
- ``alphabet`` là tập ký tự xuất hiện trong các mẫu cấm.
- Ký tự không nằm trong ``alphabet`` luôn đưa về trạng thái gốc ``0``.
- Mẫu rỗng ``""`` khớp với mọi xâu (kể cả xâu rỗng), nên mọi trạng thái đều bị
  đánh dấu cấm.
"""
from collections import deque

__all__ = ["AhoCorasick"]


class AhoCorasick:
    """Ô-tô-mát Aho–Corasick hoàn chỉnh cho một tập mẫu cấm."""

    def __init__(self, patterns=()):
        if isinstance(patterns, str):
            patterns = [patterns]
        unique_patterns = []
        seen = set()
        for p in patterns:
            if not isinstance(p, str):
                raise TypeError("Mẫu cấm phải là chuỗi")
            if p not in seen:
                seen.add(p)
                unique_patterns.append(p)
        self.patterns = tuple(unique_patterns)

        children = [{}]
        terminal = [False]
        alphabet_set = set()
        for p in self.patterns:
            if p == "":
                terminal[0] = True
                continue
            node = 0
            for ch in p:
                alphabet_set.add(ch)
                nxt = children[node].get(ch)
                if nxt is None:
                    nxt = len(children)
                    children[node][ch] = nxt
                    children.append({})
                    terminal.append(False)
                node = nxt
            terminal[node] = True

        n_states = len(children)
        alphabet = tuple(sorted(alphabet_set))
        fail = [0] * n_states
        go = [{} for _ in range(n_states)]
        bad = [False] * n_states
        bad[0] = terminal[0]

        q = deque()
        for ch in alphabet:
            child = children[0].get(ch)
            if child is None:
                go[0][ch] = 0
            else:
                go[0][ch] = child
                fail[child] = 0
                q.append(child)

        while q:
            state = q.popleft()
            bad[state] = terminal[state] or bad[fail[state]]
            f = fail[state]
            for ch in alphabet:
                child = children[state].get(ch)
                if child is None:
                    go[state][ch] = go[f][ch]
                else:
                    fail[child] = go[f][ch]
                    go[state][ch] = child
                    q.append(child)

        self._go = go
        self._bad = bad
        self.alphabet = alphabet

    @property
    def num_states(self):
        return len(self._go)

    @property
    def has_empty_pattern(self):
        return bool(self.patterns) and "" in self.patterns

    def step(self, state, ch):
        """Trạng thái AC kế tiếp (kể cả trạng thái đã khớp mẫu cấm)."""
        return self._go[state].get(ch, 0)

    def is_forbidden(self, state):
        """``True`` nếu trạng thái đã khớp ít nhất một mẫu cấm."""
        return self._bad[state]

    def advance(self, state, ch):
        """Trạng thái kế tiếp, hoặc ``None`` nếu vừa khớp mẫu cấm."""
        nxt = self.step(state, ch)
        return None if self._bad[nxt] else nxt

    def contains(self, text):
        """``True`` nếu ``text`` chứa ít nhất một mẫu cấm."""
        if self._bad[0]:
            return True
        state = 0
        for ch in text:
            state = self.step(state, ch)
            if self._bad[state]:
                return True
        return False

    def accepts(self, text):
        """``True`` nếu ``text`` không chứa mẫu cấm nào."""
        return not self.contains(text)

    def __contains__(self, text):
        return self.contains(text)
