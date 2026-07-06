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

def main():
    loadPrcFileData('', 'win-size 1920 1080')
    app = RubikCubeSolverGUI()
    # あらかじめサンプルを入力している
    sample_arrangement = [int(c) for c in list("646455232644525515565261221154233124261343363313614614")]
    app.input_screen.set_color(sample_arrangement)
    app.run()

################################################################################
# RubikCubeSolverGUI - アプリケーション全体
################################################################################
class RubikCubeSolverGUI(ShowBase):
    def __init__(self):
        ShowBase.__init__(self)
        # 全体的な設定
        self.disableMouse()
        self.camera.setPos(-5, -10, 10)
        self.camera.lookAt(0, 0, 0)
        self.setBackgroundColor(0, 0, 0)
        # ルービックキューブ入力用画面
        self.input_screen = RubikCubeSolverGUI_InputScreen(self)
        self.input_screen.commands["solve"] = self.start_solving
        # ルービックキューブのアニメーション用画面
        self.animation_screen = RubikCubeSolverGUI_AnimationScreen(self)
        self.animation_screen.commands["back"] = self.quit_animation_screen
        self.animation_screen.commands["move end"] = self.callback_move_end

    def start_solving(self):
        # kociemba library にパネルの配置を渡し, 解いてもらう (解けない場合は例外が発生する)
        solver = RubikCubeSolver(self.input_screen.get_color())
        solution = solver.solve()

        # 入力がおかしいなどの理由で解がない場合
        if solution is None:
            return

        # アニメーション用画面に解を渡し, 画面の見た目を遷移させる
        self.animation_screen.solution = solution
        self.input_screen.minimize()
        self.animation_screen.show()
        self.animation_screen.set_color(self.input_screen.get_color())

    def quit_animation_screen(self):
        self.animation_screen.hide()
        self.input_screen.maximize()
        self.input_screen.set_color(self.animation_screen.get_color())
        pass

    def callback_move_end(self):
        # パネルの色の再設定
        c = self.animation_screen.get_color()
        print("".join(map(lambda n: str(n), c)))
        self.input_screen.set_color(c)

################################################################################
# RubikCubeSolverGUI_InputScreen - ルービックキューブの色配置を入力する画面
################################################################################
class RubikCubeSolverGUI_InputScreen:
    def __init__(self, showbase):
        self.panels = InputPanels(showbase.pixel2d)
        self.panels.setPos(50, 0, -50)
        self.panels.set_panel_width(100)
        # ボタンが押されたときに呼び出される関数を入れておくもの
        # 一部は RubikCubeSolverGUI.__init__ で設定される
        self.commands = {}
        # ボタンなどは, すべての以下のノードの子として作られる
        self.gui_root = showbase.pixel2d.attachNewNode(PandaNode(""))
        # ボタンとか作る
        BUTTONS = [ # x, y, title, command, extra arguments
            [   0,  100, "Solve",    "solve",   None],
            [ 800,  100, "Help",     "help",    None],
            [1600,  100, "Quit",     "quit",    None],
            [   0,  400, "Sample 1", "sample1", None],
            [ 800,  400, "Sample 2", "sample2", None],
            [1600,  400, "Sample 3", "sample3", None]]
        for x, y, title, cmd, callback in BUTTONS:
            # パラメータの与え方は適当なので, あとできちんとする
            b = DirectButton(text = title, scale=0.07,
                             pos = (x/2048, 0, -y/1536),
                             command=self.on_button_click,
                             extraArgs = [cmd])
            b.wrtReparentTo(self.gui_root)
            self.commands[cmd] = callback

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

    # 表示・非表示・最小化など
    def show(self):
        self.panels.set_panel_width(100)
        self.panels.show()
        self.gui_root.show()
    def hide(self):
        self.panels.hide()
        self.gui_root.hide()
    def minimize(self):
        self.panels.set_panel_width(50)
        self.panels.disable()
        self.gui_root.hide()
        pass
    def maximize(self):
        self.panels.set_panel_width(100)
        self.panels.enable()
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
        # 色名に対応するキー入力により, 選択中のパネルの色を変更する
        for c in ['w', 'r', 'b', 'o', 'g', 'y']:
            self.accept(c, self.change_color, [[c]])

    # 入力用のパネルを作る
    def _create_panel(self, i, j, c):
        p = self.Panel(self)
        p.setPos(j * self.panel_width, 0, -i * self.panel_width)
        p.set_panel_color(c)
        p.fore.bind(DGG.B1RELEASE, self.panel_mouse_click, [[p, i, j]])
        p.fore.bind(DGG.ENTER, self.panel_mouse_enter, [[p, i, j]])
        p.fore.bind(DGG.EXIT, self.panel_mouse_leave, [[p, i, j]])
        return p

    # パネルのサイズを変更する
    def get_panel_width(self): return self.panel_width
    def set_panel_width(self, width):
        self.panel_width = width
        for i, j in product(range(9), range(12)):
            p = self.panel_holder[i][j]
            if p is None: continue
            p.set_panel_width(width)
            p.setPos(j * width, 0, -i * width)

    # パネルがクリックされたとき
    def panel_mouse_click(self, extra_args, mouse_pos):
        panel = extra_args[0]
        self.cursor = (extra_args[1], extra_args[2])
        if self.control_down:
            panel.select()
        else:
            # パネルが複数枚選択されている場合は選択を解除する
            # そうでない場合はクリックされたパネルの色を変える
            selected_panels = self.get_selected_panels()
            for p in selected_panels: p.unselect()
            panel.select()
            if len(selected_panels) <= 1: panel.rotate_color()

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
            self.set_panel_width(parent.panel_width)
            self.fore["frameColor"] = FACE_COLORS[FACE_COLOR_ID_WHITE]
            self.unselect()

        # パネルの色を取得あるいは設定する
        def get_panel_color(self):
            return self.color_id
        def set_panel_color(self, color_id):
            self.color_id = color_id
            self.fore["frameColor"] = FACE_COLORS[color_id]

        # パネルの幅を設定する
        def set_panel_width(self, w):
            b = w * 0.05
            self.back["frameSize"] = (0, w, -w, 0)
            self.fore["frameSize"] = (b, w - b, - w + b, -b)

        # 色をローテーションする
        def rotate_color(self):
            if self.color_id < FACE_COLOR_ID_MAX:
                self.set_panel_color(self.color_id + 1)
            else:
                self.set_panel_color(1)

        # パネルを選択する
        # とりあえずパネルの縁の色を変えているが, もっとかっこよくしたい
        def select(self):
            self.selected = True
            self.back["frameColor"] = (1.0, 0.5, 0.5, 1.0)

        # パネルを選択されていない状態にする
        def unselect(self):
            self.selected = False
            self.back["frameColor"] = (0.0, 0.0, 0.0, 1.0)

        # マウスがパネルの上に侵入したときに呼ばれる
        # かっこいい色にする処理を書いてください
        def on_mouse_enter(self): pass

        # マウスがパネルから出て行ったときに呼ばれる
        # かっこいい色から元に戻しておいてください
        def on_mouse_leave(self): pass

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
        self.gui_root = showbase.pixel2d.attachNewNode(PandaNode(""))
        self.gui_root.hide()
        # ボタンとか作る
        BUTTONS = [
            [ 500, 800, "<<",   "prev cont",  self.command_prev_cont],
            [ 700, 800, "<",    "prev",       self.command_prev],
            [1100, 800, "stop", "stop",       self.command_stop],
            [1500, 800, ">",    "next",       self.command_next],
            [1700, 800, ">>",   "next cont",  self.command_next_cont],
            [-900, 800, "back", "back",       None]]
        for x, y, title, cmd, callback in BUTTONS:
            # パラメータの与え方は適当なので, あとできちんとする
            b = DirectButton(text = title, scale=0.07,
                             pos = (x/2048, 0, -y/1536),
                             command=self.on_button_click,
                             extraArgs = [cmd])
            self.buttons[cmd] = b
            b.wrtReparentTo(self.gui_root)
            self.commands[cmd] = callback

    def on_button_click(self, cmd):
        callback = self.commands[cmd]
        if callback is not None: callback()
        else: print("No callback function is set. command =", cmd)

    def command_next(self):
        try:
            m = self.solution.next()
            self.disable_buttons()
            self.cube_model.rotate_face(m[0], m[1])
        except StopIteration:
            self.continue_animation = 0
            self.enable_buttons()
            pass

    def command_prev(self):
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
