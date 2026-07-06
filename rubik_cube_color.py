# 色の ID
FACE_COLOR_ID_BLACK  = 0 # キューブの見えない面に使われている
FACE_COLOR_ID_WHITE  = 1
FACE_COLOR_ID_RED    = 2
FACE_COLOR_ID_BLUE   = 3
FACE_COLOR_ID_ORANGE = 4
FACE_COLOR_ID_GREEN  = 5
FACE_COLOR_ID_YELLOW = 6
FACE_COLOR_ID_MAX    = FACE_COLOR_ID_YELLOW

# 色の ID と実際の色との対応表
FACE_COLORS = [
    (0.0, 0.0, 0.0, 1.0), # 0: black as (R, G, B, A)
    (1.0, 1.0, 1.0, 1.0), # 1: white
    (1.0, 0.0, 0.0, 1.0), # 2: red
    (0.3, 0.3, 1.0, 1.0), # 3: blue
    (1.0, 0.5, 0.0, 1.0), # 4: orange
    (0.0, 0.9, 0.0, 1.0), # 5: green
    (1.0, 1.0, 0.0, 1.0)] # 6: yellow

# 色の頭文字と色 ID の対応表
FACE_COLOR_INITIAL = {
    '.' : FACE_COLOR_ID_BLACK,
    'W' : FACE_COLOR_ID_WHITE,
    'R' : FACE_COLOR_ID_RED,
    'B' : FACE_COLOR_ID_BLUE,
    'O' : FACE_COLOR_ID_ORANGE,
    'G' : FACE_COLOR_ID_GREEN,
    'Y' : FACE_COLOR_ID_YELLOW, }
