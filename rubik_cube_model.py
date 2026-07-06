from itertools import *
from functools import *

from panda3d.core import *
from direct.showbase.ShowBase import ShowBase
from direct.showbase.Loader import Loader
from direct.gui.OnscreenText import OnscreenText
from direct.gui.DirectGui import *
from direct.task import Task

from rubik_cube_color import *

######################################################################
# Permutation -- 置換を表すクラス
######################################################################
# このクラスは集合 { 0, 1, ..., n } の置換を表す (番号は 0 から始めていることに注意)
# SymPy などを用いても良かったが, それは overkill なので, 最小限のものをハンドメイドした
class Permutation:
    def __init__(self, table : list, m = None):
        self.table = table.copy()
        if m is None: m = max(self.table)
        n = len(self.table)
        if n < m: self.table.extend(range(n, m))
        self.check_validity()

    # 置換になっているか検証し, だめだったら例外を投げる
    # デバッグ時には大変お世話になっておりますが, 完成後は要らないかも
    def check_validity(self):
        m = len(self.table)
        if any([not p[0] == p[1] for p in zip(sorted(self.table), range(m))]):
            raise(ValueError("Error: Invalid permutation"))

    # 置換の合成
    def __mul__(self, other):
        return Permutation([self.table[c] for c in other.table])

    # 逆置換
    def invert(self):
        m = len(self.table)
        t = [0 for _ in range(0, m)]
        for i in range(0, m): t[self.table[i]] = i
        return Permutation(t)

    # 互換の積に分解し, そのリストを返す
    # 互換は [i, j] (i < j) という形のリストで表される
    def transpositions(self):
        t = self.table.copy()
        s = []
        for i in range(0, len(t) - 1):
            j = t[i: ].index(i) + i
            if j == i: continue
            t[i], t[j] = t[j], t[i]
            s.append([i, j])
        return reversed(s)

    # 隣接互換 [i, i + 1] の積に分解し, そのリストを返す
    # テスト用：以下のコードを実行すると x と y は同じになる
    # x = Permutation([5, 3, 4, 1, 2, 0])
    # a = x.adjcent_transpositions()
    # y = reduce(lambda a, b: a * b, map(lambda t: Permutation.cyclic(t, len(c.table)), a))
    def adjcent_transpositions(self):
        adj = []
        for i, j in self.transpositions():
            adj.extend([k - 1, k] for k in range(j, i, -1))
            adj.extend([k, k + 1] for k in range(i + 1, j))
        return adj

    # リストを受け取り, 置換を適用したものを返す
    def permute(self, x : list):
        m = len(self.table)
        y = x.copy()
        for i in range(0, m): x[self.table[i]] = y[i]

    # 置換を n 乗する (指数 n は負の整数でもよい)
    # 指数 n は高々一桁程度を想定しており, 速度などは何ら考慮されていない
    def power(self, n):
        if n == 0:
            return Permutation.identity(len(self.table))
        if n > 0:
            return self * self.power(n - 1)
        if n < 0:
            return self.invert().power(-n)

    # 二乗する
    def square(self):
        return self.power(2)

    # 巡回置換を生成する
    @staticmethod
    def cyclic(cycle, m = None):
        if m is None: m = max(cycle) + 1
        p = list(range(0, m))
        for i in range(0, len(cycle)):
            p[cycle[i - 1]] = cycle[i]
        return Permutation(p, m)

    # 恒等置換を生成する
    @staticmethod
    def identity(m):
        return Permutation.cyclic([], m)

######################################################################
# CubeSymmetry -- 立方体の回転対称群を表すクラス
######################################################################
# CubeSymmetry は立方体の回転対称性を取り扱う Permutation の派生クラスである
# 立方体は (0, 0, 0) を中心に xy, yz, zx 平面と平行な面を持っていると仮定する
# 対称性は 4 文字 0, 1, 2, 3 の置換として表現されており,
# 各文字 i は, 方向ベクトルを CUBE_DIAG_DIR_VEC[i] とする立方体の対角線を表す
class CubeSymmetry(Permutation):
    CUBE_DIAG_DIR_VEC = [(-1, -1, +1), (+1, -1, +1), (+1, +1, +1), (-1, +1, +1)]

    def __init__(self, table : list):
        super().__init__(table)

    # 以下は親クラスのメソッドを上書きするもの
    # Python の流儀がわからないが, 親クラスで仮想関数にしておくほうが標準的だったかもしれない
    def __mul__(self, other):
        result = super().__mul__(other)
        result.__class__ = CubeSymmetry
        return result

    def power(self, n):
        result = super().power(n)
        result.__class__ = CubeSymmetry
        return result

    def invert(self):
        result = super().invert()
        result.__class__ = CubeSymmetry
        return result

    # このインスタンスの表す回転を四元数 panda3d.core.Quat として返す
    # 計算のロジックを間違えないようにかなり回りくどい計算を行っているが,
    # 入力は高々 4! = 24 通りなので, 速度が欲しいなら, あらかじめテーブルでも作っておくべきであろう
    # 実際は, 今のところ特に速度は必要としていないので, これでよしとしている
    def as_quaternion(self):
        # 以下の関数は隣接互換 [i, i + 1] と対応する回転を表す四元数を返す.
        # 隣接互換 [i, i + 1] はベクトル v[i] + v[i + 1] を軸とする 180 度回転と対応している.
        # ここで v[i] = CUBE_DIAG_DIR_VEC[i] である.
        def adj_trans_to_quad(t):
            i = t[0]; assert t[1] == i + 1
            v = Vec3(CubeSymmetry.CUBE_DIAG_DIR_VEC[i])
            w = Vec3(CubeSymmetry.CUBE_DIAG_DIR_VEC[i + 1])
            q = Quat(); q.setFromAxisAngle(180, (v + w).normalized())
            return q
        # 隣接互換の積に分解した後, 上の関数で変換したものを全部かける
        return reduce(lambda p, q: p * q,
            map(adj_trans_to_quad, self.adjcent_transpositions()),
            Quat(1, 0, 0, 0))

    # このインスタンスの表す回転を HPR で返す
    def as_hpr(self):
        # 四元数を HPR に変換するルーチンはライブラリに用意されている
        h, p, r = self.as_quaternion().getHpr()
        # しかし角度の計算誤差がひどい場合があるようだ
        # 正しい角度は 90 度の倍数に限られるから, それに丸めてしまった
        def round90(x): return round(x / 90.0) * 90
        return Vec3(round90(h), round90(p), round90(r))

    # as_face_permutation は, このインスタンスの表す回転を, 立方体の面の置換として返す
    # これも as_quaternion と同様にまわりくどいことをしているが,
    # もし速度を求めるなら, あらかじめテーブルでも作っておくほうがよかろう
    # まず, 隣接互換 [i, i + 1] が引き起こす面の入れ替えをリストとして用意しておく
    FACE_PERMUTATION_BY_ADJCENT_TRANSPOSITION_0 = [
        [["U", "F"], ["L", "R"], ["B", "D"]], # (i = 0) U <-> F, L <-> R, B <-> D
        [["U", "R"], ["L", "D"], ["F", "B"]], # (i = 1)
        [["U", "B"], ["L", "R"], ["F", "D"]]] # (i = 2)

    # kociemba library の面の番号付け URFDLB に応じて, { 0, 1, ..., 6 } の置換に変換しておく
    def _convert_face_permutation(t):
        def convert(pair):
            i, j = map(lambda f: list("URFDLB").index(f), pair)
            return Permutation.cyclic([i, j], 6)
        return reduce(lambda p, q: p * q, map(convert, t))

    FACE_PERMUTATION_BY_ADJCENT_TRANSPOSITION \
        = list(map(_convert_face_permutation, \
                   FACE_PERMUTATION_BY_ADJCENT_TRANSPOSITION_0))

    def as_face_permutation(self):
        def adj_trans_to_face_permutation(t):
            i = t[0]; assert t[1] == i + 1
            return self.FACE_PERMUTATION_BY_ADJCENT_TRANSPOSITION[i]
        return reduce(lambda p, q: p * q,
            map(adj_trans_to_face_permutation, self.adjcent_transpositions()),
            Permutation.identity(6))

# キューブの場所には 0 から 26 までの番号がつけられている
# 以下は面 U, R, F, D, L, B に属するキューブの番号を一覧にしたもの
FACE_CUBE_INDICES = {
    'U': [  0,  1,  2,  3,  4,  5,  6,  7,  8],
    'R': [  8,  5,  2, 17, 14, 11, 26, 23, 20],
    'F': [  6,  7,  8, 15, 16, 17, 24, 25, 26],
    'D': [ 24, 25, 26, 21, 22, 23, 18, 19, 20],
    'L': [  0,  3,  6,  9, 12, 15, 18, 21, 24],
    'B': [  2,  1,  0, 11, 10,  9, 20, 19, 18]
}

# 各面における90度回転 (ルービックキューブの外側からみて時計回り) がキューブの配列に引き起こす置換
# 例えば U は「上面のキューブを時計回りにひとつずつずらす」という置換を2回繰り返したものになっている
# もちろんその結果を書けばよいのだが, ミスを防ぐために, あえて計算している
FACE_CUBE_PERMUTATIONS = {
    'U': Permutation.cyclic([ 0,  1,  2,  5,  8,  7,  6,  3], 27).square(),
    'R': Permutation.cyclic([ 8,  5,  2, 11, 20, 23, 26, 17], 27).square(),
    'F': Permutation.cyclic([ 6,  7,  8, 17, 26, 25, 24, 15], 27).square(),
    'D': Permutation.cyclic([24, 25, 26, 23, 20, 19, 18, 21], 27).square(),
    'L': Permutation.cyclic([ 0,  3,  6, 15, 24, 21, 18,  9], 27).square(),
    'B': Permutation.cyclic([ 2,  1,  0,  9, 18, 19, 20, 11], 27).square()
}

# 立方体の対称性 (x, y, z 軸まわり, 右ねじの向きに 90 度回転)
CUBE_SYMMETRY_X_90DEG = CubeSymmetry([2, 3, 1, 0])
CUBE_SYMMETRY_Y_90DEG = CubeSymmetry([1, 3, 0, 2])
CUBE_SYMMETRY_Z_90DEG = CubeSymmetry([1, 2, 3, 0])

# 回転の引き起こす立方体の対称性
FACE_CUBE_SYMMETRIES = {
    'U': CUBE_SYMMETRY_Z_90DEG.invert(),
    'R': CUBE_SYMMETRY_X_90DEG.invert(),
    'F': CUBE_SYMMETRY_Y_90DEG,
    'D': CUBE_SYMMETRY_Z_90DEG,
    'L': CUBE_SYMMETRY_X_90DEG,
    'B': CUBE_SYMMETRY_Y_90DEG.invert(),
}

# 対応する置換を HPR で表したもの
# 注意: これらは CubeSymmetry.as_hpr の返り値とは違う
# 元々どういうつもりだったのか, よくわからない
# 下記のコード内で必要としているところもあるので消せない
FACE_CUBE_ROTATIONS_HPR = {
    'U': Vec3(-90,   0,   0),
    'R': Vec3(  0, -90,   0),
    'F': Vec3(  0,   0, +90),
    'D': Vec3(+90,   0,   0),
    'L': Vec3(  0, +90,   0),
    'B': Vec3(  0,   0, -90)
}

######################################################################
# RubikCubeModel -- ルービックキューブおよびその回転する様子を描画するクラス
######################################################################
class RubikCubeModel():
    def __init__(self, showbase):
        self.showbase = showbase
        self.root = showbase.render.attachNewNode(PandaNode('rotating_cubes_node'))
        self.node_cubes_all = showbase.render.attachNewNode(PandaNode('rotating_cubes_node'))
        self.node_cubes_rot = showbase.render.attachNewNode(PandaNode('rotating_cubes_node'))
        self.node_cubes_all.reparentTo(self.root)
        self.node_cubes_rot.reparentTo(self.root)
        self.callback = None
        self.rotation_interval = 1
        # 27個のキューブを生成する
        self.cubes = [None for _ in range(27)]
        for i, j, k in product(range(3), range(3), range(3)):
            c = self.Cube(showbase)
            c.root.reparentTo(self.node_cubes_all)
            self.cubes[i * 9 + j * 3 + k] = c
        # 位置を調整する
        self.justify_cube_arrangements()
        # とりあえずデフォルトの色を塗っておく
        self.set_color()

    # ルービックキューブを構成する, キューブのひとつひとつを表すクラス
    # キューブの回転・移動は, self.root に対して操作をすればよい
    class Cube:
        def __init__(self, showbase):
            self.showbase = showbase
            self.root = self.showbase.render.attachNewNode(PandaNode('cube'))
            self.root.reparentTo(self.showbase.render)
            self.root.setPos(0, 0, 0)
            self.root.setHpr(0, 0, 0)
            # 以下のリストで示される位置と角度にしたがって面を配置し, 結果として立方体が作られる
            # 各面は self.root の子ノードとなっており, self.root.children[?] でアクセスできる
            configure = [
                [Vec3( 0.0,  0.0,  0.5), Vec3(0,   0,   0)], # U
                [Vec3( 0.5,  0.0,  0.0), Vec3(0,   0,  90)], # R
                [Vec3( 0.0, -0.5,  0.0), Vec3(0,  90,   0)], # F
                [Vec3( 0.0,  0.0, -0.5), Vec3(0,   0, 180)], # D
                [Vec3(-0.5,  0.0,  0.0), Vec3(0,   0, -90)], # L
                [Vec3( 0.0,  0.5,  0.0), Vec3(0, -90,   0)]] # B
            for pos, hpr in configure:
                face = self._create_square()
                face.reparentTo(self.root)
                face.setColor(FACE_COLORS[FACE_COLOR_ID_BLACK])
                face.setHpr(hpr)
                face.setPos(pos)
            # キューブの回転と対応する置換
            # 初期状態では恒等置換であり, 回転していない状態になっている
            self.rotation = CubeSymmetry([0,1,2,3])
            # キューブの各面の色 (最初はとりあえず黒で塗っている)
            self.face_colors = [FACE_COLOR_ID_BLACK for _ in range(6)]

        # 点 (0, 0, 0) を中心とする辺の長さが 1 の正方形を作る
        @staticmethod
        def _create_square():
            format = GeomVertexFormat.get_v3n3()
            vdata = GeomVertexData("square vertices", format, Geom.UH_static)
            vertex = GeomVertexWriter(vdata, "vertex")
            normal = GeomVertexWriter(vdata, "normal")
            vertex.add_data3(+.5, +.5, 0)
            vertex.add_data3(-.5, +.5, 0)
            vertex.add_data3(-.5, -.5, 0)
            vertex.add_data3(+.5, -.5, 0)
            for _ in range(4): normal.add_data3(0, 0, 1)
            prim = GeomTriangles(Geom.UH_static)
            prim.add_vertices(0, 1, 2)
            prim.add_vertices(2, 3, 0)
            geom = Geom(vdata)
            geom.add_primitive(prim)
            node = GeomNode("square node")
            node.add_geom(geom)
            return NodePath(node)

        # キューブの面は self.root.children[?] でアクセスできるが,
        # キューブが回転した後は, どの面が上になっているか計算しないとわからない.
        # 以下のルーチンは self.rotation の情報をもとに面 U, R, F, D, L, B に対応する番号を返す
        def get_face_index(self, face):
            n = list("URFDLB").index(face)
            p = self.rotation.as_face_permutation().invert()
            return p.table[n]

        # 面 U, R, F, D, L, B を返す
        def get_face(self, face):
            return self.root.children[self.get_face_index(face)]

        # 指定した面の色を取得あるいは設定する
        def get_face_color(self, face):
            return self.face_colors[self.get_face_index(face)]
        def set_face_color(self, face, color_id):
            n = self.get_face_index(face)
            self.face_colors[n] = color_id
            self.root.children[n].setColor(FACE_COLORS[color_id])

    # ルービックキューブ全体を隠す, あるいは現す
    def hide(self): self.root.hide()
    def show(self): self.root.show()

    # ルービックキューブ全体の色を設定する
    # 色として None を指定するとデフォルトの色に設定される
    def set_color(self, colors = None):
        if colors is None:
            s = "WWWWWWWWWBBBBBBBBBRRRRRRRRRYYYYYYYYYGGGGGGGGGOOOOOOOOO"
            colors = [FACE_COLOR_INITIAL[c] for c in list(s)]
        for face, n in zip(list("URFDLB"), range(0, 6)):
            for i, j in zip(FACE_CUBE_INDICES[face], range(0, 9)):
                self.cubes[i].set_face_color(face, colors[9 * n + j])

    # ルービックキューブ全体の色のリストを取得する
    def get_color(self):
        c = []
        for face, n in zip(list("URFDLB"), range(0, 6)):
            for i, j in zip(FACE_CUBE_INDICES[face], range(0, 9)):
                c.append(self.cubes[i].get_face_color(face))
        return c

    # 計算誤差などのためにキューブの位置がずれていく可能性があるので,
    # キューブの配置などの情報から真の位置に設定しなおすルーチン
    def justify_cube_arrangements(self):
        for i, j, k in product(range(3), range(3), range(3)):
            c = self.cubes[i * 9 + j * 3 + k]
            # キューブの位置を合わせる
            c.root.setPos((k - 1) * 1.05, (1 - j) * 1.05, (1 - i) * 1.05)
            # キューブの回転角を再設定する
            # あまり真面目に考えなかったので, なんで invert が必要なのかわからない.
            # とてもやばい.
            c.root.setHpr(c.rotation.invert().as_hpr())

    # 面 f をキューブの外から見たときに時計回りに90度の回転を, 面 f に対して連続して k 回行う
    # 排他処理などは特にしていないので, 回転中にこのメソッドが呼び出されるとルービックキューブが壊れる
    def rotate_face(self, f, k):
        # k % 4 == 0 なら回転しないので帰る
        if k % 4 == 0: return
        # まず self.node_cubes_rot の回転角をゼロにしておく
        # しかる後に, f で指定される面にあるキューブたちを self.node_cubes_rot の子ノードにする
        # キューブの回転は, 実際には self.node_cubes_rot を回転させることで実行される
        self.node_cubes_rot.setHpr(0,0,0)
        for n in FACE_CUBE_INDICES[f]:
            self.cubes[n].root.wrtReparentTo(self.node_cubes_rot)
        # キューブの回転のアニメーションをするタスクを追加
        self.showbase.taskMgr.add(self.task_rotate_cubes, appendTask = True, extraArgs = [[
            # この回転によって動くことになるキューブのリスト
            FACE_CUBE_INDICES[f],
            # 最終的にキューブたちに対して引き起こされる置換
            FACE_CUBE_PERMUTATIONS[f].power(k),
            # キューブに引き起こされる回転
            FACE_CUBE_SYMMETRIES[f].power(k),
            # キューブに引き起こされる回転
            FACE_CUBE_ROTATIONS_HPR[f] * k,
            # 回転にかける時間 (in seconds)
            self.rotation_interval * abs(k)
        ]])

    # キューブが回転するアニメーションにおいて使われるコールバック関数
    # extra_args については, 上で taskMgr に task_rotate_cubes を追加しているところの説明を見よ
    def task_rotate_cubes(self, extra_args, task):
        # 指定された時間内は, キューブを回転させるというタスクを継続する
        hpr = extra_args[3]
        if task.time < extra_args[4]:
            r = task.time / extra_args[4]
            self.node_cubes_rot.setHpr(hpr * r)
            return Task.cont
        # 以下はタスク終了後の処理
        self.node_cubes_rot.setHpr(hpr)
        # 回転されるキューブは self.node_cubes_rot が親ノードになっているので, これを元に戻す
        for n in extra_args[0]:
            self.cubes[n].root.wrtReparentTo(self.node_cubes_all)
        # キューブのリストを置換し, 計算誤差の累積を避けるためにキューブの位置を再調整する
        # 実際のところ, あまりズレているようには見えないので, 必要ないかもしれない
        for n in extra_args[0]:
            self.cubes[n].rotation = extra_args[2] * self.cubes[n].rotation
        extra_args[1].permute(self.cubes)
        self.justify_cube_arrangements()
        # 回転が終わったよって伝える
        if self.callback is not None: self.callback()
        return Task.done
