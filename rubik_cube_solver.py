# pykociemba [https://github.com/muodov/kociemba] wrapper routines
import pykociemba.search

# RubikCubeSolver(色配置) とすれば解 (RubikCubeSolution class) が返ってくる
# エラー処理を全くしていないので pykociemba の仕様を読んでエラー処理をする必要がある
class RubikCubeSolver:
    def __init__(self, color_cfg):
        table = {}
        print("configuration   : ", "".join([str(x) for x in color_cfg]))
        # 各面の真ん中の色を取得して表にしておく
        for f, n in zip(list("URFDLB"), range(6)):
            table[color_cfg[9 * n + 4]] = f
        # 入力を Kociemba 形式になおしておく
        self.k_input = "".join([table[c] for c in color_cfg])
        print("kociemba input  : ", self.k_input)

    def solve(self):
        search = pykociemba.search.Search()
        # エラー処理を何もしていないぜ
        # やばいぜ
        result = search.solution(self.k_input, 21, 1000, False)
        print("kociemba output : ", result)
        return RubikCubeSolution(result)

# ルービックキューブの解法を保存するためのクラス
# __init__ の処理を隠蔽したかったのと, 双方向イテレータのように使いたかっただけ
class RubikCubeSolution:
    # kociemba library の出力を整形しておく
    # 例えば "F' B D2" は [["F", -1], ["B", 1], ["D", 2]] に変換されて self.moves に保存される
    def __init__(self, solution_str):
        self.current = 0
        self.moves = []
        for s in solution_str.split(" "):
            if len(s) == 0:
                continue
            if len(s) == 1:
                self.moves.append([s, 1])
            else:
                f = s[0]
                d = (-1 if s[1] == "'" else int(s[1]))
                self.moves.append([f, d])

    # 次の手順を返す
    def next(self):
        if not self.current < len(self.moves): raise StopIteration()
        result = self.moves[self.current]
        self.current += 1
        return result

    # 前の手順を返す
    def prev(self):
        if not self.current > 0: raise StopIteration()
        self.current -= 1
        return self.moves[self.current]
