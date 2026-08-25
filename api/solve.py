"""Vercel Python Serverless Function: ルービックキューブの解法を計算する API。

POST /api/solve
  body: {"colors": [54文字の配列 ("W","R","B","O","G","Y" のいずれか)]}
        並び順は U,R,F,D,L,B の各面 9 マスずつ (kociemba の標準展開図と同じ順)。
  戻り値: {"moves": [{"face": "R", "dir": 1}, ...], "notation": "R U2 F' ...", "length": N}
        dir は 1 = 時計回り90度, -1 = 反時計回り90度, 2 = 180度。
"""
import contextlib
import io
import json
import os
import sys

from http.server import BaseHTTPRequestHandler

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from rubik_cube_solver import RubikCubeSolver, RubikCubeSolution  # noqa: E402
import pykociemba.search  # noqa: E402

ERROR_MESSAGES = {
    "1": "各色がちょうど9マスずつになっていません。",
    "2": "辺(エッジ)の配置が不正です。",
    "3": "辺の向きが不正です(1個だけ反転しています)。",
    "4": "角(コーナー)の配置が不正です。",
    "5": "角の向きが不正です(1個だけひねれています)。",
    "6": "角または辺が2個だけ入れ替わっています(配置が不正です)。",
    "7": "解を見つけられませんでした。",
    "8": "計算がタイムアウトしました。",
}


def move_to_notation(face, d):
    if d == 1:
        return face
    if d == -1:
        return face + "'"
    return face + str(d)


class handler(BaseHTTPRequestHandler):
    def _send_json(self, status, obj):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", 0) or 0)
            raw = self.rfile.read(length) if length else b"{}"
            data = json.loads(raw or b"{}")
        except Exception:
            self._send_json(400, {"error": "リクエストの形式が不正です。"})
            return

        colors = data.get("colors")
        if not isinstance(colors, list) or len(colors) != 54:
            self._send_json(400, {"error": "54個の色データ(colors)が必要です。"})
            return

        try:
            with contextlib.redirect_stdout(io.StringIO()):
                solver = RubikCubeSolver(colors)
        except KeyError:
            self._send_json(
                400,
                {
                    "error": "各面の中心の色が重複しているか、使われていない色があります。"
                },
            )
            return
        except Exception as e:
            self._send_json(400, {"error": "入力の解析に失敗しました: %s" % e})
            return

        # 既に揃っている場合、探索ライブラリは深さ0の解を返せない仕様なので先に判定する。
        if solver.k_input == "UUUUUUUUURRRRRRRRRFFFFFFFFFDDDDDDDDDLLLLLLLLLBBBBBBBBB":
            self._send_json(200, {"moves": [], "notation": "", "length": 0})
            return

        try:
            search = pykociemba.search.Search()
            with contextlib.redirect_stdout(io.StringIO()):
                result = search.solution(solver.k_input, 21, 1000, False).strip()
        except Exception as e:
            self._send_json(500, {"error": "求解中にエラーが発生しました: %s" % e})
            return

        if result.startswith("Error"):
            code = result.split(" ")[-1]
            self._send_json(
                400, {"error": ERROR_MESSAGES.get(code, "解を求められませんでした (%s)。" % result)}
            )
            return

        solution = RubikCubeSolution(result)
        moves = [{"face": f, "dir": d} for f, d in solution.moves]
        notation = " ".join(move_to_notation(f, d) for f, d in solution.moves)
        self._send_json(200, {"moves": moves, "notation": notation, "length": len(moves)})

    def do_GET(self):
        self._send_json(405, {"error": "POST メソッドを使用してください。"})
