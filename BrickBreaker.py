import tkinter as tk
import random

# -----------------------------
# GameObject (parent class)
# -----------------------------
class GameObject(object):
    def __init__(self, canvas, item):
        self.canvas = canvas
        self.item = item

    def get_position(self):
        return self.canvas.coords(self.item)

    def move(self, x, y):
        self.canvas.move(self.item, x, y)

    def delete(self):
        self.canvas.delete(self.item)


# -----------------------------
# Brick Class
# -----------------------------
class Brick(GameObject):
    # warna dasar untuk brick biasa (neon-ish)
    COLORS = {1: '#4CC9F0', 2: '#F72585', 3: '#B5179E'}

    def __init__(self, canvas, x, y, hits, power_type=None):
        self.width = 75
        self.height = 20
        self.hits = hits
        self.power_type = power_type   # brick spesial

        color = Brick.COLORS[hits]

        # warna khusus kalau brick power-up
        if self.power_type == 'multiball':
            color = '#FFD93D'   # emas
        elif self.power_type == 'extend':
            color = '#38B000'   # hijau neon

        item = canvas.create_rectangle(
            x - self.width / 2,
            y - self.height / 2,
            x + self.width / 2,
            y + self.height / 2,
            fill=color,
            outline='#1E1E2E',
            width=2,
            tags=('brick', 'game')
        )
        super(Brick, self).__init__(canvas, item)

    def hit(self):
        """Mengurangi hits. Return True kalau brick hancur."""
        self.hits -= 1
        if self.hits == 0:
            self.delete()
            return True
        else:
            # kalau bukan power up, ubah warna sesuai sisa hits
            if self.power_type is None:
                self.canvas.itemconfig(self.item, fill=Brick.COLORS[self.hits])
            return False


# -----------------------------
# Ball Class
# -----------------------------
class Ball(GameObject):
    def __init__(self, canvas, x, y, game):
        self.radius = 10
        self.direction = [1, -1]
        self.speed = 5                # kecepatan awal (akan di-set per level)
        self.game = game              # referensi ke game
        item = canvas.create_oval(
            x - self.radius, y - self.radius,
            x + self.radius, y + self.radius,
            fill='#F1FAEE',
            outline='#A8DADC',
            width=2,
            tags='game'
        )
        super(Ball, self).__init__(canvas, item)

    def update(self):
        coords = self.get_position()
        width = self.canvas.winfo_width()
        if coords[0] <= 0 or coords[2] >= width:
            self.direction[0] *= -1
        if coords[1] <= 0:
            self.direction[1] *= -1
        x = self.direction[0] * self.speed
        y = self.direction[1] * self.speed
        self.move(x, y)

    def collide(self, game_objects):
        coords = self.get_position()
        x = (coords[0] + coords[2]) * 0.5
        if len(game_objects) > 1:
            self.direction[1] *= -1
        elif len(game_objects) == 1:
            game_object = game_objects[0]
            coords = game_object.get_position()
            if x > coords[2]:
                self.direction[0] = 1
            elif x < coords[0]:
                self.direction[0] = -1
            else:
                self.direction[1] *= -1

        for game_object in game_objects:
            if isinstance(game_object, Brick):
                # ambil titik tengah SEBELUM brick dihapus
                center_x, center_y = self.game.center_of(game_object)

                destroyed = game_object.hit()

                # SPEED UP setiap kena brick
                if self.speed < 20:
                    self.speed += 0.3

                # SCORE SYSTEM
                if destroyed:
                    self.game.add_score(100)
                    self.game.brick_destroyed()

                    # POWER UP kalau brick spesial
                    if game_object.power_type is not None:
                        self.game.activate_powerup(game_object.power_type)
                        self.game.show_floating_text(center_x, center_y, 'POWER UP!')
                else:
                    self.game.add_score(30)


# -----------------------------
# Paddle Class
# -----------------------------
class Paddle(GameObject):
    def __init__(self, canvas, x, y):
        self.width = 90
        self.height = 12
        self.ball = None
        item = canvas.create_rectangle(
            x - self.width / 2,
            y - self.height / 2,
            x + self.width / 2,
            y + self.height / 2,
            fill='#FFB703',
            outline='#E76F51',
            width=2,
            tags='game'
        )
        super(Paddle, self).__init__(canvas, item)

    def set_ball(self, ball):
        self.ball = ball

    def move(self, offset):
        coords = self.get_position()
        width = self.canvas.winfo_width()
        if coords[0] + offset >= 0 and coords[2] + offset <= width:
            super(Paddle, self).move(offset, 0)
            if self.ball is not None:
                self.ball.move(offset, 0)


# -----------------------------
# Game Class (main)
# -----------------------------
class Game(tk.Frame):
    def __init__(self, master):
        super(Game, self).__init__(master)
        self.master = master
        self.width = 610
        self.height = 400

        self.canvas = tk.Canvas(
            self, bg='#0B1020',
            width=self.width,
            height=self.height,
            highlightthickness=0
        )
        self.canvas.pack()
        self.pack()

        # ---- STATE UTAMA ----
        self.state = 'menu'  # 'menu', 'level_select', 'playing', 'paused'

        # ---- LEVEL SYSTEM ----
        self.level_unlocked = {
            1: True,
            2: False,
            3: False
        }
        self.current_level = 1

        # config per level (bisa kamu modif)
        self.level_config = {
            1: {"ball_speed": 5},
            2: {"ball_speed": 6},
            3: {"ball_speed": 7},
        }

        # variable game (diisi saat mulai main)
        self.lives = 3
        self.items = {}
        self.ball = None
        self.extra_balls = []
        self.score = 0
        self.score_hud = None
        self.bricks_destroyed_count = 0
        self.paused = False
        self.pause_text = None
        self.hud = None
        self.hud_bar = None
        self.title_text = None
        self.paddle = None

        self.menu_buttons = []

        self.canvas.focus_set()
        self.show_main_menu()

    # -----------------------------
    # Background
    # -----------------------------
    def draw_background(self):
        """Gradient + grid + bintang, beda warna per state/level."""
        self.canvas.delete('bg')

        # pilih warna berdasarkan state & level
        if self.state in ('menu', 'level_select'):
            colors = ['#020617', '#030712', '#020617', '#111827']
        else:
            if self.current_level == 1:
                colors = ['#020617', '#082F49', '#0B1120', '#020617']  # biru gelap
            elif self.current_level == 2:
                colors = ['#1F0028', '#4C1D95', '#6D28D9', '#1F0028']  # ungu neon
            else:  # level 3
                colors = ['#022C22', '#064E3B', '#065F46', '#022C22']  # hijau neon

        h_segment = self.height / len(colors)
        for i, c in enumerate(colors):
            self.canvas.create_rectangle(
                0, i * h_segment,
                self.width, (i + 1) * h_segment,
                fill=c, outline=c, tags='bg'
            )

        # grid pixel (garis tipis)
        grid_size = 20
        for x in range(0, self.width, grid_size):
            self.canvas.create_line(
                x, 0, x, self.height,
                fill='#0f172a',
                tags='bg'
            )
        for y in range(0, self.height, grid_size):
            self.canvas.create_line(
                0, y, self.width, y,
                fill='#020617',
                tags='bg'
            )

        # titik-titik “bintang”
        for _ in range(60):
            x = random.randint(0, self.width)
            y = random.randint(50, self.height)
            r = random.choice([1, 1, 2])
            self.canvas.create_oval(
                x - r, y - r, x + r, y + r,
                fill='#1F2937',
                outline='',
                tags='bg'
            )

    def center_of(self, game_object):
        coords = game_object.get_position()
        if len(coords) != 4:
            # fallback kalau objek sudah kehapus
            return self.width / 2, self.height / 2
        x1, y1, x2, y2 = coords
        return (x1 + x2) / 2, (y1 + y2) / 2

    def show_floating_text(self, x, y, text):
        """Text kecil yang muncul sebentar (smooth)."""
        label = self.canvas.create_text(
            x, y,
            text=text,
            font=('Terminal', 10, 'bold'),
            fill='#FBBF24',
            tags='game'
        )

        def animate(step=0):
            if step > 18:
                self.canvas.delete(label)
                return
            self.canvas.move(label, 0, -1.5)
            self.after(20, lambda: animate(step + 1))

        animate()

    # -----------------------------
    # MENU UTAMA
    # -----------------------------
    def show_main_menu(self):
        self.state = 'menu'
        self.canvas.delete('all')
        self.draw_background()

        self.menu_buttons = []

        title = self.canvas.create_text(
            self.width / 2, 120,
            text='PIXEL NEON\nBRICK BREAKER',
            font=('Terminal', 20, 'bold'),
            fill='#22D3EE',
            justify='center',
            tags='menu'
        )

        subtitle = self.canvas.create_text(
            self.width / 2, 190,
            text='PRESS PLAY TO START',
            font=('Terminal', 10),
            fill='#FBBF24',
            tags='menu'
        )

        play_btn = self.create_menu_button(
            x=self.width / 2,
            y=240,
            text='PLAY',
            fill='#22C55E',
            hover='#4ADE80',
            command=self.show_level_select
        )

        exit_btn = self.create_menu_button(
            x=self.width / 2,
            y=290,
            text='EXIT',
            fill='#F97373',
            hover='#FCA5A5',
            command=self.exit_game
        )

        self.menu_buttons.extend([play_btn, exit_btn])

        self.canvas.bind('<Motion>', self.on_menu_motion)
        self.canvas.bind('<Button-1>', self.on_menu_click)

    def create_menu_button(self, x, y, text, fill, hover, command=None):
        w, h = 160, 36
        rect = self.canvas.create_rectangle(
            x - w / 2, y - h / 2,
            x + w / 2, y + h / 2,
            fill=fill,
            outline='#0B1020',
            width=3,
            tags='menu'
        )
        label = self.canvas.create_text(
            x, y,
            text=text,
            font=('Terminal', 14, 'bold'),
            fill='#020617',
            tags='menu'
        )
        return {
            'rect': rect,
            'label': label,
            'fill': fill,
            'hover': hover,
            'command': command,
            'locked': False
        }

    def on_menu_motion(self, event):
        """Hover effect di menu & level select."""
        for btn in self.menu_buttons:
            x1, y1, x2, y2 = self.canvas.coords(btn['rect'])
            locked = btn.get('locked', False)
            if x1 <= event.x <= x2 and y1 <= event.y <= y2 and not locked:
                self.canvas.itemconfig(btn['rect'], fill=btn['hover'])
            else:
                self.canvas.itemconfig(btn['rect'], fill=btn['fill'])

    def on_menu_click(self, event):
        for btn in self.menu_buttons:
            x1, y1, x2, y2 = self.canvas.coords(btn['rect'])
            if x1 <= event.x <= x2 and y1 <= event.y <= y2:
                if btn.get('locked', False):
                    # level locked, bisa kasih efek/text kalau mau
                    return
                if btn['command']:
                    btn['command']()
                break

    def exit_game(self):
        self.master.destroy()

    # -----------------------------
    # LEVEL SELECT SCREEN
    # -----------------------------
    def show_level_select(self):
        self.state = 'level_select'
        self.canvas.delete('all')
        self.draw_background()

        self.menu_buttons = []

        title = self.canvas.create_text(
            self.width / 2, 90,
            text='SELECT LEVEL',
            font=('Terminal', 18, 'bold'),
            fill='#E5E7EB',
            tags='menu'
        )

        # bikin button level 1-3
        start_y = 150
        gap = 50
        for lvl in range(1, 4):
            unlocked = self.level_unlocked.get(lvl, False)
            if unlocked:
                # warna level 1 = hijau
                fill = '#22C55E'
                hover = '#4ADE80'
            else:
                # warna locked = abu gelap
                fill = '#4B5563'
                hover = '#4B5563'   # locked tidak berubah warna saat hover

            text = f'LEVEL {lvl}'   # <-- tidak ada lagi [LOCKED]


            def make_cmd(level=lvl, can_play=unlocked):
                if not can_play:
                    return None
                return lambda: self.start_new_game(level)

            btn = self.create_menu_button(
                x=self.width / 2,
                y=start_y + (lvl - 1) * gap,
                text=text,
                fill=fill,
                hover=hover,
                command=make_cmd()
            )
            if not unlocked:
                btn['locked'] = True
            self.menu_buttons.append(btn)

        # tombol back
        back_btn = self.create_menu_button(
            x=self.width / 2,
            y=start_y + 3 * gap,
            text='BACK',
            fill='#F97373',
            hover='#FCA5A5',
            command=self.show_main_menu
        )
        self.menu_buttons.append(back_btn)

        self.canvas.bind('<Motion>', self.on_menu_motion)
        self.canvas.bind('<Button-1>', self.on_menu_click)

    # -----------------------------
    # Setup Game dari Level Select
    # -----------------------------
    def start_new_game(self, level=1):
        self.state = 'playing'
        self.current_level = level

        self.canvas.unbind('<Motion>')
        self.canvas.unbind('<Button-1>')
        self.canvas.delete('all')

        # reset variable game
        self.lives = 3
        self.score = 0
        self.bricks_destroyed_count = 0
        self.items = {}
        self.ball = None
        self.extra_balls = []
        self.paused = False
        self.pause_text = None
        self.hud = None
        self.hud_bar = None
        self.title_text = None

        # background sesuai level
        self.draw_background()

        # HUD bar
        self.hud_bar = self.canvas.create_rectangle(
            0, 0, self.width, 50,
            fill='#111827',
            outline='',
            tags=('hud',)
        )

        # judul kecil
        self.title_text = self.canvas.create_text(
            self.width / 2, 25,
            text=f'PIXEL NEON - LEVEL {self.current_level}',
            font=('Terminal', 14, 'bold'),
            fill='#E5E7EB',
            tags=('hud',)
        )

        # Paddle & bricks layout sesuai level
        self.paddle = Paddle(self.canvas, self.width / 2, 330)
        self.items[self.paddle.item] = self.paddle

        self.build_level_layout(self.current_level)

        # setup game text + kontrol
        self.setup_game()

        self.canvas.focus_set()
        self.canvas.bind('<Left>', lambda _: self.paddle.move(-12))
        self.canvas.bind('<Right>', lambda _: self.paddle.move(12))
        self.canvas.bind('p', lambda _: self.toggle_pause())

    def build_level_layout(self, level):
        """Atur pola brick untuk setiap level."""
        if level == 1:
            # layout standar 3 baris
            col = 0
            for x in range(5, self.width - 5, 75):
                cx = x + 37.5
                power_top = 'multiball' if col % 5 == 0 else None
                power_mid = 'extend' if col % 7 == 0 else None

                self.add_brick(cx, 70, 3, power_top)   # baris atas
                self.add_brick(cx, 95, 2, power_mid)   # tengah
                self.add_brick(cx, 120, 1)             # bawah
                col += 1

        elif level == 2:
            # lebih susah: 4 baris, lebih rapat
            col = 0
            for x in range(5, self.width - 5, 75):
                cx = x + 37.5
                power_top = 'multiball' if col % 4 == 0 else None
                power_mid = 'extend' if col % 6 == 0 else None

                self.add_brick(cx, 60, 3, power_top)
                self.add_brick(cx, 85, 2, power_mid)
                self.add_brick(cx, 110, 2)
                self.add_brick(cx, 135, 1)
                col += 1

        elif level == 3:
            # 5 baris, pola zigzag
            col = 0
            for x in range(5, self.width - 5, 75):
                cx = x + 37.5
                power_top = 'multiball' if col % 3 == 0 else None
                power_mid = 'extend' if col % 4 == 0 else None

                self.add_brick(cx, 55, 3, power_top)
                self.add_brick(cx, 80, 3)
                if col % 2 == 0:
                    self.add_brick(cx, 105, 2, power_mid)
                    self.add_brick(cx, 130, 1)
                else:
                    self.add_brick(cx, 105, 1)
                    self.add_brick(cx, 130, 2, power_mid)
                self.add_brick(cx, 155, 1)
                col += 1

    # -----------------------------
    # Setup & HUD
    # -----------------------------
    def setup_game(self):
        self.add_ball()
        # atur kecepatan bola awal berdasarkan level
        cfg = self.level_config.get(self.current_level, {})
        base_speed = cfg.get("ball_speed", 5)
        self.ball.speed = base_speed

        self.update_lives_text()
        self.update_score_text()
        self.text = self.canvas.create_text(
            self.width / 2, self.height / 2,
            text='Press SPACE to start',
            font=('Terminal', 16, 'bold'),
            fill='#E5E7EB',
            tags='hud'
        )
        self.canvas.bind('<space>', lambda _: self.start_game())

    def add_ball(self):
        if self.ball is not None:
            self.ball.delete()
        for b in self.extra_balls:
            b.delete()
        self.extra_balls = []

        paddle_coords = self.paddle.get_position()
        x = (paddle_coords[0] + paddle_coords[2]) * 0.5
        self.ball = Ball(self.canvas, x, 310, self)
        self.paddle.set_ball(self.ball)

    def spawn_extra_ball(self):
        """Power up: buat bola tambahan dari posisi bola utama."""
        if self.ball is None:
            return
        coords = self.ball.get_position()
        x = (coords[0] + coords[2]) * 0.5
        y = (coords[1] + coords[3]) * 0.5
        new_ball = Ball(self.canvas, x, y, self)
        new_ball.direction = [-self.ball.direction[0], self.ball.direction[1]]
        new_ball.speed = self.ball.speed
        self.extra_balls.append(new_ball)

    def add_brick(self, x, y, hits, power_type=None):
        brick = Brick(self.canvas, x, y, hits, power_type)
        self.items[brick.item] = brick

    def update_lives_text(self):
        text = f'Lives: {self.lives}'
        if self.hud is None:
            self.hud = self.canvas.create_text(
                70, 25,
                text=text,
                font=('Terminal', 12, 'bold'),
                fill='#F97316',
                tags='hud'
            )
        else:
            self.canvas.itemconfig(self.hud, text=text)

    def update_score_text(self):
        text = f'Score: {self.score}'
        if self.score_hud is None:
            self.score_hud = self.canvas.create_text(
                self.width - 80, 25,
                text=text,
                font=('Terminal', 12, 'bold'),
                fill='#22C55E',
                tags='hud'
            )
        else:
            self.canvas.itemconfig(self.score_hud, text=text)

    def add_score(self, points):
        self.score += points
        self.update_score_text()

    def brick_destroyed(self):
        self.bricks_destroyed_count += 1

    # POWER UP handler
    def activate_powerup(self, power_type):
        if power_type == 'extend':
            self.extend_paddle()
        elif power_type == 'multiball':
            self.spawn_extra_ball()

    def extend_paddle(self):
        """Perbesar paddle (ada batas maksimum)."""
        max_width = 200
        if self.paddle.width >= max_width:
            return

        self.paddle.width *= 1.5
        if self.paddle.width > max_width:
            self.paddle.width = max_width

        coords = self.paddle.get_position()
        center_x = (coords[0] + coords[2]) / 2
        new_half = self.paddle.width / 2
        new_coords = [
            center_x - new_half,
            coords[1],
            center_x + new_half,
            coords[3]
        ]
        self.canvas.coords(self.paddle.item, *new_coords)

    # -----------------------------
    # Control game
    # -----------------------------
    def start_game(self):
        self.canvas.unbind('<space>')
        self.canvas.delete(self.text)
        self.paddle.ball = None
        self.game_loop()

    def toggle_pause(self):
        if self.ball is None:
            return
        self.paused = not self.paused
        if self.paused:
            self.pause_text = self.canvas.create_text(
                self.width / 2,
                self.height / 2,
                text='PAUSED',
                font=('Terminal', 20, 'bold'),
                fill='#FACC15',
                tags='hud'
            )
        else:
            if self.pause_text is not None:
                self.canvas.delete(self.pause_text)
                self.pause_text = None
            self.game_loop()

    def show_overlay(self, msg, after_callback=None):
        """Panel tengah waktu win / lose."""
        panel = self.canvas.create_rectangle(
            self.width / 2 - 200, self.height / 2 - 80,
            self.width / 2 + 200, self.height / 2 + 80,
            fill='#020617',
            outline='#F97316',
            width=3,
            tags='hud'
        )
        text = self.canvas.create_text(
            self.width / 2, self.height / 2 - 10,
            text=msg,
            font=('Terminal', 16, 'bold'),
            fill='#F9FAFB',
            tags='hud'
        )
        sub = self.canvas.create_text(
            self.width / 2, self.height / 2 + 30,
            text='Press ENTER to continue\nPress ESC to exit',
            font=('Terminal', 10),
            fill='#9CA3AF',
            tags='hud'
        )

        def on_enter(_evt=None):
            self.canvas.unbind('<Return>')
            self.canvas.unbind('<Escape>')
            if after_callback:
                after_callback()

        def on_escape(_evt=None):
            self.master.destroy()

        self.canvas.bind('<Return>', on_enter)
        self.canvas.bind('<Escape>', on_escape)

    def unlock_next_level(self):
        """Buka level berikutnya setelah menang."""
        if self.current_level == 1:
            self.level_unlocked[2] = True
        elif self.current_level == 2:
            self.level_unlocked[3] = True

    def game_loop(self):
        if self.paused:
            return

        self.check_collisions()

        num_bricks = len(self.canvas.find_withtag('brick'))
        if num_bricks == 0:
            # MENANG LEVEL
            self.ball.speed = None
            for b in self.extra_balls:
                b.speed = None

            self.unlock_next_level()

            msg = f'LEVEL {self.current_level} CLEARED!\nScore: {self.score}'
            # setelah ENTER -> balik ke level select
            self.show_overlay(msg, after_callback=self.show_level_select)
            return

        # cek bola utama jatuh
        if self.ball.get_position()[3] >= self.height:
            self.ball.speed = None
            for b in self.extra_balls:
                b.delete()
            self.extra_balls = []

            self.lives -= 1
            self.update_lives_text()
            if self.lives < 0:
                # GAME OVER: balik ke main menu setelah ENTER
                msg = f'GAME OVER\nScore: {self.score}'
                self.show_overlay(msg, after_callback=self.show_main_menu)
            else:
                self.after(1000, self.setup_game)
            return

        # update semua bola
        self.ball.update()
        alive_extra = []
        for b in self.extra_balls:
            if b.get_position()[3] >= self.height:
                b.delete()
            else:
                b.update()
                alive_extra.append(b)
        self.extra_balls = alive_extra

        self.after(50, self.game_loop)

    def check_collisions(self):
        # bola utama
        self._check_collisions_for_ball(self.ball)
        # bola tambahan
        for b in self.extra_balls:
            self._check_collisions_for_ball(b)

    def _check_collisions_for_ball(self, ball):
        if ball is None:
            return
        ball_coords = ball.get_position()
        items = self.canvas.find_overlapping(*ball_coords)
        objects = [self.items[x] for x in items if x in self.items]
        ball.collide(objects)


# -----------------------------
# Main program
# -----------------------------
if __name__ == '__main__':
    root = tk.Tk()
    root.title("Pixel Neon Brick Breaker")
    root.resizable(False, False)
    game = Game(root)
    game.mainloop()
