# main.py（最終版：文字小／二段J／30秒／着地安定／追従／400x600）
import random, sys, math, pygame

# ----------------
# 基本設定
# ----------------
WIDTH, HEIGHT = 400, 600
FPS = 60

GRAVITY = 0.6
JUMP_VELOCITY = -12
PLAYER_SPEED = 5

PLATFORM_WIDTH_MIN, PLATFORM_WIDTH_MAX = 80, 150
PLATFORM_GAP_MIN, PLATFORM_GAP_MAX = 80, 140
PLATFORM_MARGIN_X = 10
START_PLATFORM_Y = HEIGHT - 60
TARGET_CAM_Y_RATIO = 0.4
TIME_LIMIT = 30.0  # 秒

# 色
BG = (240, 250, 255)
PLAYER_COLOR = (60, 80, 255)
PLATFORM_COLOR = (50, 180, 90)
PLATFORM_MOVE_COLOR = (230, 160, 60)
TEXT = (30, 30, 40)
SHADOW = (0, 0, 0)

pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Climb Up!")
clock = pygame.time.Clock()

def jp_font(size):
    path = pygame.font.match_font('meiryo,ms gothic,arial unicode ms')
    return pygame.font.Font(path, size)

# フォント（小さめ）
FONT = jp_font(18)   # スコア・タイマー
SMALL = jp_font(14)  # 説明など
BIG = jp_font(28)    # タイトル

# ----------------
# プレイヤー（二段ジャンプ＋足場追従）
# ----------------
class Player:
    def __init__(self, x, y):
        self.w, self.h = 36, 46
        self.x = x
        self.y = y
        self.vx = 0.0
        self.vy = 0.0
        self.on_ground = False
        self.max_jumps = 2
        self.jumps_left = self.max_jumps
        self.standing_on = None  # いま乗っている足場

    @property
    def rect(self):
        return pygame.Rect(int(self.x), int(self.y), self.w, self.h)

    def update(self, keys):
        self.vx = 0.0
        if keys[pygame.K_LEFT] or keys[pygame.K_a]:
            self.vx = -PLAYER_SPEED
        if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
            self.vx = PLAYER_SPEED

        # 乗っている間は足場の横移動ぶんを加算
        if self.on_ground and self.standing_on is not None:
            self.x += self.standing_on.vx

        # 自分の移動
        self.x += self.vx
        self.vy += GRAVITY
        self.y += self.vy

        # 画面端の簡易制限
        if self.x < -self.w * 0.5:
            self.x = -self.w * 0.5
        if self.x + self.w > WIDTH + self.w * 0.5:
            self.x = WIDTH + self.w * 0.5 - self.w

    def can_jump(self):
        return self.jumps_left > 0

    def jump(self):
        if self.can_jump():
            self.vy = JUMP_VELOCITY
            self.on_ground = False
            self.standing_on = None
            self.jumps_left -= 1

    def landed(self, platform):
        self.on_ground = True
        self.jumps_left = self.max_jumps
        self.standing_on = platform

    def draw(self, surf, cam_y):
        r = self.rect.move(0, -cam_y)
        shadow = r.move(2, 2)
        pygame.draw.rect(surf, (80, 80, 100), shadow, border_radius=6)
        pygame.draw.rect(surf, PLAYER_COLOR, r, border_radius=6)

# ----------------
# 足場（vxを保持）
# ----------------
class Platform:
    def __init__(self, x, y, w, moving=False, move_range=60, move_speed=1.6):
        self.x = float(x)
        self.y = float(y)
        self.w = float(w)
        self.h = 14
        self.moving = moving
        self.origin_x = float(x)
        self.move_range = float(move_range)
        self.move_speed = float(move_speed)
        self.t = random.random() * 1000.0
        self.prev_x = float(x)
        self.vx = 0.0  # 前フレームからの横移動量

    @property
    def rect(self):
        return pygame.Rect(int(self.x), int(self.y), int(self.w), self.h)

    def update(self):
        self.prev_x = self.x
        if self.moving:
            self.t += self.move_speed
            self.x = self.origin_x + (self.move_range * math.sin(self.t * 0.02))
        self.vx = self.x - self.prev_x

    def draw(self, surf, cam_y):
        r = self.rect.move(0, -cam_y)
        color = PLATFORM_MOVE_COLOR if self.moving else PLATFORM_COLOR
        pygame.draw.rect(surf, color, r, border_radius=6)

# ----------------
# 着地判定（前足→今足で上面をまたいだら着地）
# ----------------
def collide_player_platforms(player, platforms, prev_bottom):
    if player.vy <= 0:
        return
    pr = player.rect
    new_bottom = pr.bottom
    eps = 6  # 取りこぼし対策のゆとり
    for p in platforms:
        r = p.rect
        overlap_x = pr.right > r.left + 1 and pr.left < r.right - 1
        crossed = (prev_bottom <= r.top + eps) and (new_bottom >= r.top - eps)
        if overlap_x and crossed:
            player.y = r.top - player.h
            player.vy = 0.0
            player.landed(p)
            return

# ----------------
# 足場生成
# ----------------
def make_platform_row(top_y):
    w = random.randint(PLATFORM_WIDTH_MIN, PLATFORM_WIDTH_MAX)
    x = random.randint(PLATFORM_MARGIN_X, WIDTH - PLATFORM_MARGIN_X - w)
    moving = random.random() < 0.18
    if moving:
        move_range = random.randint(40, 90)
        speed = random.uniform(1.0, 2.0)
        return Platform(x, top_y, w, moving=True, move_range=move_range, move_speed=speed)
    return Platform(x, top_y, w)

def ensure_platforms(platforms, cam_y):
    highest = min(p.y for p in platforms) if platforms else HEIGHT
    while highest > cam_y - 300:
        gap = random.randint(PLATFORM_GAP_MIN, PLATFORM_GAP_MAX)
        highest -= gap
        platforms.append(make_platform_row(highest))
    platforms[:] = [p for p in platforms if p.y - cam_y < HEIGHT + 120]

# ----------------
# スコア（到達高さ）
# ----------------
def height_to_score(start_y, player_best_y):
    climbed = max(0, start_y - player_best_y)
    return int(climbed)

# ----------------
# 表示
# ----------------
def draw_text_center(surf, text, font, y, color=TEXT):
    img = font.render(text, True, color)
    x = (WIDTH - img.get_width()) // 2
    surf.blit(img, (x, y))

# ----------------
# メイン
# ----------------
def main():
    state = "title"
    player = Player(WIDTH // 2 - 18, START_PLATFORM_Y - 46)
    platforms = [Platform(WIDTH // 2 - 100, START_PLATFORM_Y, 200, moving=False)]

    y = START_PLATFORM_Y
    for _ in range(6):
        y -= random.randint(PLATFORM_GAP_MIN, PLATFORM_GAP_MAX)
        platforms.append(make_platform_row(y))

    cam_y = 0.0
    best_height_y = player.y
    start_y = player.y
    time_left = TIME_LIMIT

    while True:
        dt_ms = clock.tick(FPS)
        dt = dt_ms / 1000.0

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            if state == "title":
                if event.type == pygame.KEYDOWN and event.key == pygame.K_SPACE:
                    state = "play"
                    time_left = TIME_LIMIT
            elif state == "play":
                if event.type == pygame.KEYDOWN and event.key in (pygame.K_SPACE, pygame.K_UP):
                    player.jump()
            elif state == "gameover":
                if event.type == pygame.KEYDOWN and event.key == pygame.K_SPACE:
                    return main()

        keys = pygame.key.get_pressed()

        if state == "play":
            # 時間
            time_left -= dt
            if time_left <= 0.0:
                time_left = 0.0
                state = "gameover"

            # 足場→プレイヤーの順で更新（vxを使うため）
            for p in platforms:
                p.update()

            prev_bottom = player.rect.bottom
            player.update(keys)
            collide_player_platforms(player, platforms, prev_bottom)

            best_height_y = min(best_height_y, player.y)

            target = player.y - HEIGHT * TARGET_CAM_Y_RATIO
            if target < cam_y:
                cam_y = target

            ensure_platforms(platforms, cam_y)

            if player.y - cam_y > HEIGHT + 40:
                state = "gameover"

        # 描画
        screen.fill(BG)
        for i in range(6):
            shade = 252 - i * 3
            pygame.draw.rect(screen, (shade, shade, 255), (i * WIDTH // 6, 0, WIDTH // 6, HEIGHT))

        for p in platforms:
            p.draw(screen, cam_y)
        player.draw(screen, cam_y)

        # HUD（小さめ）
        score = height_to_score(start_y, best_height_y)
        score_text = f"{score} m"
        time_text = f"{time_left:04.1f} s"

        img1 = FONT.render(score_text, True, SHADOW); screen.blit(img1, (21, 19))
        img2 = FONT.render(score_text, True, TEXT);   screen.blit(img2, (20, 18))
        img3 = FONT.render(time_text, True, SHADOW);  screen.blit(img3, (WIDTH - 95 + 1, 19))
        img4 = FONT.render(time_text, True, (20, 60, 20)); screen.blit(img4, (WIDTH - 95, 18))

        if state == "title":
            draw_text_center(screen, "ひたすら上へ（30秒計測）", BIG, HEIGHT//2 - 80)
            draw_text_center(screen, "スペースでスタート",       FONT, HEIGHT//2 - 30)
            draw_text_center(screen, "← → で移動 / スペース or ↑ で2段ジャンプ", SMALL, HEIGHT//2 + 6)
        elif state == "gameover":
            draw_text_center(screen, "終了", BIG, HEIGHT//2 - 70)
            draw_text_center(screen, f"到達：{score} m", FONT, HEIGHT//2 - 22)
            draw_text_center(screen, "スペースでリスタート", SMALL, HEIGHT//2 + 18)  # R表記なし

        pygame.display.flip()

if __name__ == "__main__":
    main()
