# 1:白 2:赤 3:青 4:橙 5:緑 6:黄 (INITIAL_ARRANGEMENT の文字と対応)
#クリックによる色変化の削除，UIの変更
import math
from direct.showbase.ShowBase import ShowBase
from direct.showbase.Loader import Loader
from direct.gui.OnscreenText import OnscreenText
from direct.gui.DirectGui import *
from panda3d.core import *
from direct.task import Task
from itertools import *
import functools

from rubik_cube_color import *
from rubik_cube_model import *
from rubik_cube_solver import *

################################################################################
# サンプル配置
# 文字は INITIAL_ARRANGEMENT と同じ色文字 (W,R,B,O,G,Y), 54文字 = 9面 x 6面,
# 面の並びは U,R,F,D,L,B (RubikCubeSolver / kociemba の面順と同じ)。
# Sample 2, 3 は pycuber でランダムスクランブルを行い, kociemba.solve() で
# 実際に解けることを確認済みの配置 (別途検証スクリプトで生成)。
# Sample 1 はもともと main() にあった数字表記
# ("646455232644525515565261221154233124261343363313614614") を,
# 1:白 2:赤 3:青 4:橙 5:緑 6:黄 の対応表で文字に変換したもの。
################################################################################
SAMPLE_ARRANGEMENTS = {
    "sample1": "YOYOGGRBRYOOGRGGWGGYGRYWRRWWGORBBWRORYWBOBBYBBWBYWOYWO",
    "sample2": "BOYGWOYYOYGBGBBROBGRBBRYOBWWOGWYWYWORRRYGRGGGRYWWOBWRO",
    "reset": "WWWWWWWWWRRRRRRRRRBBBBBBBBBOOOOOOOOOGGGGGGGGGYYYYYYYYY",
}

def main():
    loadPrcFileData('', 'win-size 1920 1080')
    app = RubikCubeSolverGUI()
    # あらかじめサンプルを入力している
    sample_arrangement = [int(c) for c in list("646455232644525515565261221154233124261343363313614614")]
    app.input_screen.set_color(sample_arrangement)
    app.run()

################################################################################
# 配色 (UI 用)
################################################################################
UI_BG_COLOR       = (0.09, 0.10, 0.13, 1.0)   # 全体の背景
UI_PANEL_BG_COLOR = (0.16, 0.17, 0.21, 1.0)   # パネルを囲む背景フレーム
UI_TEXT_COLOR     = (0.92, 0.93, 0.95, 1.0)
UI_ACCENT_COLOR   = (0.98, 0.80, 0.20, 1.0)   # 見出し等のアクセントカラー

BUTTON_STYLE_PRIMARY   = {"frameColor": (0.20, 0.60, 0.35, 1.0), "text_fg": (1, 1, 1, 1)}
BUTTON_STYLE_DANGER    = {"frameColor": (0.65, 0.22, 0.22, 1.0), "text_fg": (1, 1, 1, 1)}
BUTTON_STYLE_SECONDARY = {"frameColor": (0.25, 0.35, 0.55, 1.0), "text_fg": (1, 1, 1, 1)}
BUTTON_STYLE_NEUTRAL   = {"frameColor": (0.30, 0.30, 0.34, 1.0), "text_fg": (0.9, 0.9, 0.9, 1)}

PANEL_HOVER_COLOR    = (0.45, 0.45, 0.50, 1.0)
PANEL_SELECT_COLOR   = (0.98, 0.80, 0.20, 1.0)
PANEL_NEUTRAL_COLOR  = (0.05, 0.05, 0.07, 1.0)


def make_button(parent, x, y, text, cmd, style, scale=34, text_scale=1.0, extra=None):
    """pixel2d 系ノードの子として、ピクセル座標でボタンを作るヘルパー。
    (x, y) は画面左上を原点としたピクセル座標 (右方向, 下方向が正)。"""
    kwargs = dict(style)
    b = DirectButton(
        parent=parent,
        text=text,
        text_scale=text_scale,
        scale=scale,
        pos=(x, 0, -y),
        relief=DGG.RAISED,
        borderWidth=(0.15, 0.15),
        pad=(0.6, 0.4),
        command=cmd,
        **kwargs,
    )
    return b


################################################################################
# RubikCubeSolverGUI - アプリケーション全体
################################################################################
class RubikCubeSolverGUI(ShowBase):
    # カメラの初期位置 (x, y) と高さ (z)。 見た目の向きを変えるときは,
    # この (x, y) を原点まわりに 90 度刻みで回転させる
    CAMERA_BASE_XY = (-5, -10)
    CAMERA_HEIGHT  = 10

    def __init__(self):
        ShowBase.__init__(self)
        # 全体的な設定
        self.disableMouse()
        # 視点の回転角 (0, 90, 180, 270 度の4方向)
        self._view_angle_deg = 0
        self._apply_camera_view()
        self.setBackgroundColor(*UI_BG_COLOR)
        # ルービックキューブ入力用画面
        self.input_screen = RubikCubeSolverGUI_InputScreen(self)
        self.input_screen.commands["solve"] = self.start_solving
        # ルービックキューブのアニメーション用画面
        self.animation_screen = RubikCubeSolverGUI_AnimationScreen(self)
        self.animation_screen.commands["reset"] = self.reset_to_input_screen
        self.animation_screen.commands["move end"] = self.callback_move_end
        self.animation_screen.commands["view_left"] = self.rotate_view_left
        self.animation_screen.commands["view_right"] = self.rotate_view_right

    # 現在の視点角度に基づいてカメラの位置を計算し, 原点を注視するように設定する
    def _apply_camera_view(self):
        x0, y0 = self.CAMERA_BASE_XY
        rad = math.radians(self._view_angle_deg)
        x = x0 * math.cos(rad) - y0 * math.sin(rad)
        y = x0 * math.sin(rad) + y0 * math.cos(rad)
        self.camera.setPos(x, y, self.CAMERA_HEIGHT)
        self.camera.lookAt(0, 0, 0)

    # 視点を右に回転する (計4方向をぐるっと一周できる)
    def rotate_view_right(self):
        self._view_angle_deg = (self._view_angle_deg - 45) % 360
        self._apply_camera_view()

    # 視点を左に回転する
    def rotate_view_left(self):
        self._view_angle_deg = (self._view_angle_deg + 45) % 360
        self._apply_camera_view()

    def start_solving(self):
        # kociemba library にパネルの配置を渡し, 解いてもらう
        # 解けない配置の場合, RubikCubeSolver / pykociemba 側で例外が送出されることがあるため,
        # ここで必ず捕まえてアプリが強制終了しないようにする
        try:
            solver = RubikCubeSolver(self.input_screen.get_color())
            solution = solver.solve()
        except Exception as e:
            print(f"[solve error] {type(e).__name__}: {e}")
            self.input_screen.show_message(
                "This cube cannot be solved. Please check your color input and try again.",
                error=True,
            )
            return

        # 入力がおかしいなどの理由で解がない場合
        if solution is None:
            self.input_screen.show_message(
                "This cube cannot be solved. Please check your color input and try again.",
                error=True,
            )
            return

        self.input_screen.show_message("")

        # アニメーション用画面に解を渡し, 画面の見た目を遷移させる
        self.animation_screen.solution = solution
        self.input_screen.minimize()
        self.animation_screen.show()
        self.animation_screen.set_color(self.input_screen.get_color())

    def reset_to_input_screen(self):
        # 「アニメーション中に Reset した後, もう一度 Solve すると解けない状態になる」
        # というバグへの対応。原因は主に2つ:
        #   (1) アニメーション途中で画面を切り替えても continue_animation や
        #       ボタンの disabled 状態がリセットされず, 次のアニメーション時に
        #       ボタンが反応しない/暴走する
        #   (2) 戻るときに「アニメーション画面 (3D モデル) の現在の色」を
        #       入力画面へコピーしていたため, アニメーション途中の
        #       (回転しかけで一時的に破綻した) 色がそのまま入力画面に
        #       転写され, 以後ずっと解けない配置になってしまう
        # これを避けるため, Reset では:
        #   - アニメーション関連の状態 (継続フラグ・解・ボタン disabled) を
        #     すべて初期化する
        #   - 入力画面の色は上書きしない (Solve を押す前の, 正しい配置のまま保持する)
        self.animation_screen.continue_animation = 0
        self.animation_screen.solution = None
        self.animation_screen.enable_buttons()
        self.animation_screen.hide()
        self.input_screen.maximize()

    def callback_move_end(self):
        # パネルの色の再設定
        c = self.animation_screen.get_color()
        print("".join(map(lambda n: str(n), c)))
        self.input_screen.set_color(c)

################################################################################
# RubikCubeSolverGUI_InputScreen - ルービックキューブの色配置を入力する画面
################################################################################
class RubikCubeSolverGUI_InputScreen:
    # パネル全体 (12列 x 9行) を画面のどこに置くか (通常表示時)
    PANEL_ORIGIN_X = 60
    PANEL_ORIGIN_Y = 110
    PANEL_WIDTH    = 100
    PANEL_BORDER   = 24

    # 最小化時 (Solve 後, アニメーション画面と同時表示するとき) の配置
    # 3D モデルと重ならないよう, 左上の隅にできるだけ小さくまとめる
    PANEL_ORIGIN_X_MIN = 45
    PANEL_ORIGIN_Y_MIN = 195
    PANEL_WIDTH_MIN     = 42

    def __init__(self, showbase):
        # ボタンなどは, すべての以下のノードの子として作られる
        self.gui_root = showbase.pixel2d.attachNewNode(PandaNode("input_screen_gui_root"))

        # --- タイトル ---
        self.title_text = OnscreenText(
            text="Rubik's Cube Solver",
            parent=self.gui_root,
            pos=(self.PANEL_ORIGIN_X, -70),
            align=TextNode.ALeft,
            scale=42,
            fg=UI_ACCENT_COLOR,
            shadow=(0, 0, 0, 0.6),
        )

        # --- 色パネル (展開図) を囲む背景フレーム ---
        self.panels = InputPanels(showbase.pixel2d)
        self.panels.setPos(self.PANEL_ORIGIN_X, 0, -self.PANEL_ORIGIN_Y)
        self.panels.set_panel_width(self.PANEL_WIDTH)

        panel_area_w = 12 * self.PANEL_WIDTH
        panel_area_h = 9 * self.PANEL_WIDTH
        self.panel_backdrop = DirectFrame(
            parent=showbase.pixel2d,
            frameColor=UI_PANEL_BG_COLOR,
            frameSize=(-self.PANEL_BORDER, panel_area_w + self.PANEL_BORDER,
                       -panel_area_h - self.PANEL_BORDER, self.PANEL_BORDER),
            pos=(self.PANEL_ORIGIN_X, 0, -self.PANEL_ORIGIN_Y),
        )
        self.panel_backdrop.setBin("background", 0)
        self.panels.reparentTo(showbase.pixel2d)

        # --- メッセージ欄 (エラー表示など): タイトル直下の空きスペースに配置 ---
        self.message_text = OnscreenText(
            text="",
            parent=self.gui_root,
            pos=(self.PANEL_ORIGIN_X, -108),
            align=TextNode.ALeft,
            scale=22,
            fg=(0.90, 0.35, 0.35, 1.0),
        )

        # ボタンが押されたときに呼び出される関数を入れておくもの
        # 一部は RubikCubeSolverGUI.__init__ で設定される
        self.commands = {}

        # --- 右側: 主要操作ボタン (Solve を大きく強調) ---
        right_x = self.PANEL_ORIGIN_X + panel_area_w + 2 * self.PANEL_BORDER + 140
        self.solve_button = make_button(
            self.gui_root, right_x, self.PANEL_ORIGIN_Y + 60, "Solve",
            functools.partial(self.on_button_click, "solve"),
            BUTTON_STYLE_PRIMARY, scale=48, text_scale=1.05,
        )
        # self.help_button = make_button(
        #     self.gui_root, right_x, self.PANEL_ORIGIN_Y + 160, "Help",
        #     functools.partial(self.on_button_click, "help"),
        #     BUTTON_STYLE_SECONDARY, scale=34,
        # )
        # self.quit_button = make_button(
        #     self.gui_root, right_x, self.PANEL_ORIGIN_Y + 240, "Quit",
        #     functools.partial(self.on_button_click, "quit"),
        #     BUTTON_STYLE_DANGER, scale=34,
        # )

        # --- 右側: サンプル読み込みボタン (Quit の下に縦に並べる) ---
        sample_labels = ["sample1", "sample2", "reset"]
        sample_cmds = ["sample1", "sample2", "reset"]
        sample_start_y = self.PANEL_ORIGIN_Y + 240 + 110
        sample_spacing = 90
        self.sample_buttons = []
        for i, (label, cmd) in enumerate(zip(sample_labels, sample_cmds)):
            b = make_button(
                self.gui_root, right_x, sample_start_y + i * sample_spacing, label,
                functools.partial(self.on_button_click, cmd),
                BUTTON_STYLE_NEUTRAL, scale=28,
            )
            self.sample_buttons.append(b)

        self.commands["solve"] = None
        self.commands["help"] = None
        self.commands["quit"] = None
        self.commands["sample1"] = functools.partial(self.load_sample, "sample1")
        self.commands["sample2"] = functools.partial(self.load_sample, "sample2")
        self.commands["reset"] = functools.partial(self.load_sample, "reset")

    # ボタンが押されたときの処理
    # self.commands に対応する処理が存在していれば, それを実行する
    def on_button_click(self, cmd):
        callback = self.commands[cmd]
        if callback is not None:
            callback()
        else:
            print("No callback function is set. command =", cmd)

    # 色を取得/設定する
    def get_color(self):
        return self.panels.get_panels_colors()
    def set_color(self, colors):
        return self.panels.set_panels_colors(colors)

    # サンプル配置 (SAMPLE_ARRANGEMENTS のキー) を読み込んで反映する
    def load_sample(self, key):
        letters = SAMPLE_ARRANGEMENTS[key]
        colors = [FACE_COLOR_INITIAL[c] for c in letters]
        self.set_color(colors)
        self.show_message(f"Loaded sample: {key}", error=False)

    # エラーなどのメッセージ表示
    def show_message(self, text, error=True):
        self.message_text.setText(text)
        self.message_text.setFg((0.90, 0.35, 0.35, 1.0) if error else (0.4, 0.85, 0.5, 1.0))

    # 表示・非表示・最小化など
    def show(self):
        self.panels.setPos(self.PANEL_ORIGIN_X, 0, -self.PANEL_ORIGIN_Y)
        self.panels.set_panel_width(self.PANEL_WIDTH)
        self.panels.show()
        self.panel_backdrop.show()
        self.gui_root.show()
    def hide(self):
        self.panels.hide()
        self.panel_backdrop.hide()
        self.gui_root.hide()
    def minimize(self):
        # 3D モデル表示中は, 展開図を左上の隅に小さくまとめて表示する
        # (もとの位置のまま幅だけ縮めると 3D モデルとの間隔が詰まりすぎるため,
        #  位置ごと左上に寄せて余白を確保する)
        self.panels.setPos(self.PANEL_ORIGIN_X_MIN, 0, -self.PANEL_ORIGIN_Y_MIN)
        self.panels.set_panel_width(self.PANEL_WIDTH_MIN)
        self.panels.disable()
        self.panel_backdrop.hide()
        self.gui_root.hide()
    def maximize(self):
        self.panels.setPos(self.PANEL_ORIGIN_X, 0, -self.PANEL_ORIGIN_Y)
        self.panels.set_panel_width(self.PANEL_WIDTH)
        self.panels.enable()
        self.panel_backdrop.show()
        self.gui_root.show()

# RubikCubeInputPanels の初期配置
INITIAL_ARRANGEMENT = [[FACE_COLOR_INITIAL[c] for c in list(s)] for s in [
    "...WWW......",
    "...WWW......",
    "...WWW......",
    "GGGRRRBBBOOO",
    "GGGRRRBBBOOO",
    "GGGRRRBBBOOO",
    "...YYY......",
    "...YYY......",
    "...YYY......"]]

# 入力用パネル
class InputPanels(DirectFrame):
    # 各面の中心の (行, 列) 番号を面 U, R, F, D, L, B の順に
    FACE_CENTERS = [[1, 4, 'U'], [4, 7, 'R'], [4, 4, 'F'], [7, 4, 'D'], [4, 1, 'L'], [4, 10, 'B']]

    def __init__(self, parent=None, **kw):
        # Merge keyword options with default options, and initialize superclasses
        self.defineoptions(kw, ())
        DirectFrame.__init__(self, parent)
        # パネルの幅 (in pixels)
        self.panel_width = 100
        # パネルの間隔 (パネルどうしの隙間, in pixels)
        self.panel_gap = 3
        # 初期配置をもとにして, 入力用のパネルを作ります
        self.panel_holder = [[None for _ in range(12)] for _ in range(9)]
        for i, j in product(range(9), range(12)):
            if INITIAL_ARRANGEMENT[i][j] == FACE_COLOR_ID_BLACK: continue
            self.panel_holder[i][j] = self._create_panel(i, j, INITIAL_ARRANGEMENT[i][j])
        # panel_holder にはパネルがない場所もあるので, パネル全体をリストとしてまとめておく
        # ここでは kociemba library の入力の順序でパネルを並べておくことにした
        self.panels = []
        for c in self.FACE_CENTERS:
            p = range(c[0] - 1, c[0] + 2); q = range(c[1] - 1, c[1] + 2)
            self.panels.extend([self.panel_holder[i][j] for i, j in product(p, q)])
        # 初期カーソル位置
        self.cursor = (0, 3)
        # control が押されている状態かどうか判定するためのもの
        # Keyboard.IsKeyDown のようなものが見つからなかったので……
        self.control_down = False
        self.accept("control",     self.on_control_down)
        self.accept("control-up",  self.on_control_up)
        # キーボード操作
        self.accept("arrow_up",    self.move_cursor_u)
        self.accept("arrow_right", self.move_cursor_r)
        self.accept("arrow_down",  self.move_cursor_d)
        self.accept("arrow_left",  self.move_cursor_l)
        # 色の変更は数字キー (1〜6) とクリックのみに限定し, 誤入力を防ぐ
        # 1:白 2:赤 3:青 4:橙 5:緑 6:黄 (INITIAL_ARRANGEMENT の文字と対応)
        self.COLOR_KEYS = ['w', 'r', 'b', 'o', 'g', 'y']
        for i, c in enumerate(self.COLOR_KEYS):
            self.accept(str(i + 1), self.change_color, [[c]])
        # 起動時点のカーソル位置を見た目にも反映する
        init_panel = self.panel_holder[self.cursor[0]][self.cursor[1]]
        if init_panel is not None:
            init_panel.select()

    # 入力用のパネルを作る
    def _create_panel(self, i, j, c):
        p = self.Panel(self)
        p.set_panel_color(c)
        p.fore.bind(DGG.B1RELEASE, self.panel_mouse_click, [[p, i, j]])
        p.fore.bind(DGG.ENTER, self.panel_mouse_enter, [[p, i, j]])
        p.fore.bind(DGG.EXIT, self.panel_mouse_leave, [[p, i, j]])
        return p

    # パネルのサイズを変更する (パネル間に少し隙間を空けて見やすくする)
    def get_panel_width(self): return self.panel_width
    def set_panel_width(self, width):
        self.panel_width = width
        gap = max(1, int(width * 0.03))
        self.panel_gap = gap
        for i, j in product(range(9), range(12)):
            p = self.panel_holder[i][j]
            if p is None: continue
            p.set_panel_width(width, gap)
            p.setPos(j * width, 0, -i * width)

    # パネルがクリックされたとき (色の変更はしない: 選択のみ)
    def panel_mouse_click(self, extra_args, mouse_pos):
        panel = extra_args[0]
        self.cursor = (extra_args[1], extra_args[2])
        if self.control_down:
            panel.select()
        else:
            # Ctrl を押していない通常クリックでは, 他の選択を解除して
            # クリックしたパネル 1 枚だけを選択状態にする
            self.unselect_all()
            panel.select()

    def get_selected_panels(self):
        return list(filter(lambda p: p.selected, self.panels))

    # パネルの選択を解除する
    def unselect_all(self):
        for p in self.get_selected_panels(): p.unselect()

    # マウスがパネルに入ったとき
    def panel_mouse_enter(self, extra_args, mouse_pos):
        extra_args[0].on_mouse_enter()
        return

    # マウスがパネルから出たとき
    def panel_mouse_leave(self, extra_args, mouse_pos):
        extra_args[0].on_mouse_leave()
        return

    # カーソルの上下左右移動
    def move_cursor_u(self):
        self.move_cursor(self.cursor[0] - 1, self.cursor[1])

    def move_cursor_d(self):
        self.move_cursor(self.cursor[0] + 1, self.cursor[1])

    def move_cursor_r(self):
        self.move_cursor(self.cursor[0], self.cursor[1] + 1)

    def move_cursor_l(self):
        self.move_cursor(self.cursor[0], self.cursor[1] - 1)

    def move_cursor(self, row, col):
        if row < 0: row = 0
        if row >= len(self.panel_holder): row = len(self.panel_holder) - 1
        if col < 0: col = 0
        if col >= len(self.panel_holder[0]): col = len(self.panel_holder[0]) - 1
        p = self.panel_holder[row][col]
        if p is not None:
            self.unselect_all()
            self.cursor = (row, col)
            p.select()

    # 選択されているものの色を変更する
    def change_color(self, extra_args):
        color = FACE_COLOR_INITIAL[extra_args[0].upper()]
        for p in self.get_selected_panels(): p.set_panel_color(color)

    # すべてのパネルの色をリストとして取得する
    def get_panels_colors(self):
        return [p.color_id for p in self.panels]

    # すべてのパネルに対して色を設定する
    def set_panels_colors(self, color):
        for p, c in zip(self.panels, color):
            p.set_panel_color(c)

    # 色の設定ができるように / できないようにする
    def enable(self):
        pass
    def disable(self):
        pass

    # control キーが押されているかどうかの確認用
    def on_control_down(self):
        self.control_down = True

    def on_control_up(self):
        self.control_down = False

    # 入力用のパネルを実装するクラス
    class Panel(DirectFrame):
        def __init__(self, parent, **kw):
            self.defineoptions(kw, ())
            DirectFrame.__init__(self, parent)
            # メンバ変数の設定
            self.back = DirectFrame(state=DGG.NORMAL, parent=self)
            self.fore = DirectFrame(state=DGG.NORMAL, parent=self)
            self.color_id = FACE_COLOR_ID_BLACK
            self.selected = False
            self.hovered = False
            self.set_panel_width(parent.panel_width, getattr(parent, "panel_gap", 3))
            self.fore["frameColor"] = FACE_COLORS[FACE_COLOR_ID_WHITE]
            self._refresh_border()

        # パネルの色を取得あるいは設定する
        def get_panel_color(self):
            return self.color_id
        def set_panel_color(self, color_id):
            self.color_id = color_id
            self.fore["frameColor"] = FACE_COLORS[color_id]

        # パネルの幅を設定する (gap 分だけ隙間を空けて, パネルどうしを区別しやすくする)
        def set_panel_width(self, w, gap=3):
            b = max(w * 0.05, 2)
            self.back["frameSize"] = (0, w - gap, -w + gap, 0)
            self.fore["frameSize"] = (b, w - gap - b, -w + gap + b, -b)

        # 色をローテーションする
        def rotate_color(self):
            if self.color_id < FACE_COLOR_ID_MAX:
                self.set_panel_color(self.color_id + 1)
            else:
                self.set_panel_color(1)

        # パネルを選択する
        def select(self):
            self.selected = True
            self._refresh_border()

        # パネルを選択されていない状態にする
        def unselect(self):
            self.selected = False
            self._refresh_border()

        # 枠の色を選択状態・ホバー状態に応じて更新する
        def _refresh_border(self):
            if self.selected:
                self.back["frameColor"] = PANEL_SELECT_COLOR
            elif self.hovered:
                self.back["frameColor"] = PANEL_HOVER_COLOR
            else:
                self.back["frameColor"] = PANEL_NEUTRAL_COLOR

        # マウスがパネルの上に侵入したときに呼ばれる
        def on_mouse_enter(self):
            self.hovered = True
            self._refresh_border()

        # マウスがパネルから出て行ったときに呼ばれる
        def on_mouse_leave(self):
            self.hovered = False
            self._refresh_border()

################################################################################
# RubikCubeSolverGUI_InputScreen - ルービックキューブ解法のアニメーション画面
################################################################################
class RubikCubeSolverGUI_AnimationScreen:
    def __init__(self, showbase):
        # 3D 表示されたルービックキューブ
        self.cube_model = RubikCubeModel(showbase)
        self.cube_model.callback = self.rubik_cube_model_callback
        self.cube_model.hide()
        # ルービックキューブの解
        self.solution = None
        # アニメーションの継続 (+1:順方向へ継続, 0:停止, -1:逆方向)
        self.continue_animation = 0
        # ボタンが押されたときに呼び出される関数を入れておくもの
        self.commands = {}
        # ボタンの一覧
        self.buttons = {}
        # GUI の部品は, すべての以下のノードの子として作られる
        self.gui_root = showbase.pixel2d.attachNewNode(PandaNode("animation_screen_gui_root"))
        self.gui_root.hide()

        # 中央: 再生コントロール (<<, <, stop, >, >>) をひとまとまりに配置
        center_x = 960
        control_y = 950
        control_specs = [
            (-260, "<<",   "prev cont", BUTTON_STYLE_SECONDARY, self.command_prev_cont),
            (-130, "<",    "prev",      BUTTON_STYLE_NEUTRAL,   self.command_prev),
            (   0, "Stop", "stop",      BUTTON_STYLE_DANGER,    self.command_stop),
            ( 130, ">",    "next",      BUTTON_STYLE_NEUTRAL,   self.command_next),
            ( 260, ">>",   "next cont", BUTTON_STYLE_SECONDARY, self.command_next_cont),
        ]
        for dx, title, cmd, style, callback in control_specs:
            b = make_button(
                self.gui_root, center_x + dx, control_y, title,
                callback, style, scale=32,
            )
            self.buttons[cmd] = b
            self.commands[cmd] = callback

        # 左上: リセットボタン (以前は "Back" という名前だったが,
        # アニメーション状態を初期化する意味を明確にするため "Reset" に変更)
        reset_button = make_button(
            self.gui_root, 60, 60, "Reset",
            functools.partial(self.on_button_click, "reset"),
            BUTTON_STYLE_SECONDARY, scale=30,
        )
        self.buttons["reset"] = reset_button
        self.commands["reset"] = None

        # 3D モデルの左右に視点回転ボタンを配置する (計4方向から見られるようにする)
        # 実際のカメラ回転処理は RubikCubeSolverGUI 側で行い, ここではコマンド名だけを用意する
        view_button_y = 760
        left_view_button = make_button(
            self.gui_root, 150, view_button_y, "<",
            functools.partial(self.on_button_click, "view_left"),
            BUTTON_STYLE_SECONDARY, scale=46,
        )
        right_view_button = make_button(
            self.gui_root, 1770, view_button_y, ">",
            functools.partial(self.on_button_click, "view_right"),
            BUTTON_STYLE_SECONDARY, scale=46,
        )
        self.buttons["view_left"] = left_view_button
        self.buttons["view_right"] = right_view_button
        self.commands["view_left"] = None
        self.commands["view_right"] = None

    def on_button_click(self, cmd):
        callback = self.commands[cmd]
        if callback is not None: callback()
        else: print("No callback function is set. command =", cmd)

    def command_next(self):
        # Reset 直後など, 解がまだ存在しない状態で押されても
        # エラーにならないようにガードする
        if self.solution is None:
            return
        try:
            m = self.solution.next()
            self.disable_buttons()
            self.cube_model.rotate_face(m[0], m[1])
        except StopIteration:
            self.continue_animation = 0
            self.enable_buttons()
            pass

    def command_prev(self):
        if self.solution is None:
            return
        try:
            m = self.solution.prev()
            self.disable_buttons()
            self.cube_model.rotate_face(m[0], -m[1])
        except StopIteration:
            self.continue_animation = 0
            self.enable_buttons()

    def command_next_cont(self):
        self.continue_animation = +1
        self.command_next()
        pass

    def command_prev_cont(self):
        self.continue_animation = -1
        self.command_prev()
        pass

    def command_stop(self):
        self.continue_animation = 0
        pass

    BUTTON_NAMES = ["next", "next cont", "prev", "prev cont"]
    def disable_buttons(self):
        for c in self.BUTTON_NAMES:
            self.buttons[c]["state"] = DGG.DISABLED

    def enable_buttons(self):
        for c in self.BUTTON_NAMES:
            self.buttons[c]["state"] = DGG.NORMAL

    # 色の取得・設定
    def get_color(self):
        return self.cube_model.get_color()
    def set_color(self, colors):
        self.cube_model.set_color(colors)

    # ルービックキューブ回転処理が終了したときに呼び出される
    # 現在の GUI の状況に応じて, 次の処理を行う
    def rubik_cube_model_callback(self):
        if "move end" in self.commands:
            (self.commands["move end"])()
        if self.continue_animation == +1:
            self.command_next()
        elif self.continue_animation == -1:
            self.command_prev()
        else:
            self.enable_buttons()

    def show(self):
        self.cube_model.show()
        self.gui_root.show()

    def hide(self):
        self.cube_model.hide()
        self.gui_root.hide()

if __name__ == "__main__":
    main()