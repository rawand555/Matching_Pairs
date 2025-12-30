import tkinter as tk
from tkinter import messagebox
import random
import time
import threading
import pygame
from functools import partial

# Configurations and Settings
class Config:
    BG_COLOR = "#121212"
    HEADER_COLOR = "#1F1B24"
    CARD_BACK_COLOR = "#4A90E2"
    CARD_FRONT_COLOR = "#F0F0F0"
    MATCHED_COLOR = "#00FF7F"
    TEXT_COLOR = "#F0F0F0"
    TIMER_COLOR = "#FFD700"

    TITLE_FONT = ("Consolas", 28, "bold")
    BUTTON_FONT = ("Consolas", 14)
    LABEL_FONT = ("Consolas", 14)
    CARD_FONT = ("Consolas", 26, "bold")

    WINDOW_PADDING = 20
    CARD_WIDTH = 5
    CARD_HEIGHT = 2
    GRID_PADX = 5
    GRID_PADY = 5

    FLIP_DELAY = 900
    HINT_DELAY = 1800
    TIMER_UPDATE_INTERVAL = 1

    CLICK_SOUND = "click.wav"
    CORRECT_SOUND = "correct.wav"
    WRONG_SOUND = "wrong.wav"
    BACKGROUND_MUSIC = "background.mp3"

    GRID_SIZES = {"easy": 4, "medium": 6, "hard": 8}

    EMOJIS = [
        "🐶","🐱","🐰","🐻","🦊","🐸","🐼","🐯",
        "🍎","🌟","🚀","🍕","🎸","🌈","⚽","🎂",
        "🦄","🍦","🚲","🎨","📚","🔔","🌺","🎤",
        "🏀","🍉","🦋","🎭","🍇","🎹","🌻","🍒"
    ]

    EMOJI_COLORS = {
        "🐶": "#FF9999","🐱": "#99CCFF","🐰": "#FFFF99","🐻": "#CC9966","🦊": "#FFCC66",
        "🐸": "#66FF66","🐼": "#CCCCCC","🐯": "#FF9966",
        "🍎": "#FF6B6B","🌟": "#FFE066","🚀": "#A3D9FF","🍕": "#FFB347",
        "🎸": "#D9B3FF","🌈": "#FF99C8","⚽": "#7AE582","🎂": "#FFB3BA",
        "🦄": "#E0BBE4","🍦": "#FDFD96","🚲": "#84DCC6","🎨": "#FFA69E",
        "📚": "#CDB4DB","🔔": "#FFD166","🌺": "#FF8CC6","🎤": "#A0CED9",
        "🏀": "#FF9F1C","🍉": "#E71D36","🦋": "#8AC6D1","🎭": "#C44536",
        "🍇": "#6A0572","🎹": "#118AB2","🌻": "#FFD700","🍒": "#E63946"
    }

    LEVEL_EMOJIS = {
        "easy": EMOJIS[:8],
        "medium": EMOJIS[:18],
        "hard": EMOJIS[:32]
    }

# Sound manager
class SoundManager:
    def __init__(self):
        try:
            pygame.mixer.init()
            self.correct = pygame.mixer.Sound(Config.CORRECT_SOUND)
            self.wrong = pygame.mixer.Sound(Config.WRONG_SOUND)
            self.click = pygame.mixer.Sound(Config.CLICK_SOUND)
            pygame.mixer.music.load(Config.BACKGROUND_MUSIC)
            self.enabled = True
        except Exception as e:
            print("Sound init failed:", e)
            self.enabled = False

    def play_correct(self):
        if self.enabled: self.correct.play()

    def play_wrong(self):
        if self.enabled: self.wrong.play()

    def play_click(self):
        if self.enabled: self.click.play()

    def start_music(self):
        if self.enabled: pygame.mixer.music.play(-1)

    def stop_music(self):
        if self.enabled: pygame.mixer.music.stop()

sound_manager = SoundManager()

# Menu
class Menu:
    def __init__(self, root):
        self.root = root
        root.title("Memory Match Game")
        root.geometry("450x400")
        root.configure(bg=Config.BG_COLOR)

        frame = tk.Frame(root, bg=Config.BG_COLOR)
        frame.pack(expand=True)

        tk.Label(frame, text="🧠 MEMORY MATCH 🧩",
                 font=Config.TITLE_FONT,
                 bg=Config.BG_COLOR,
                 fg=Config.TEXT_COLOR).pack(pady=30)

        levels = [("Easy (4x4)", "easy", "#00A9FF"),
                  ("Medium (6x6)", "medium", "#FFBB00"),
                  ("Hard (8x8)", "hard", "#FF4040")]

        for text, lvl, color in levels:
            tk.Button(frame, text=text, font=Config.BUTTON_FONT,
                      bg=color, fg="white",
                      command=lambda l=lvl, c=color: self.start(l, c)
                      ).pack(fill="x", pady=10)

    def start(self, level, color):
        self.root.withdraw()
        Game(tk.Toplevel(self.root), level, color, self.root)

# Card
class Card:
    def __init__(self, btn, value, game):
        self.button = btn
        self.value = value
        self.game = game
        self.flipped = False
        self.matched = False
        btn.config(command=self.flip)

    def flip(self):
        if self.matched or self.game.lock_flips or self in self.game.flipped_cards:
            return
        sound_manager.play_click()
        self.flipped = True
        self.button.config(text=self.value,
                           bg=Config.EMOJI_COLORS.get(self.value))
        self.game.check_match(self)

    def hide(self):
        self.flipped = False
        self.button.config(text="", bg=Config.CARD_BACK_COLOR)

    def match(self):
        self.matched = True
        self.button.config(bg=Config.MATCHED_COLOR, state="disabled")

    def reveal(self):
        self.button.config(text=self.value, bg=Config.EMOJI_COLORS.get(self.value))

# Game
class Game:
    def __init__(self, root, level, color, menu):
        self.root = root
        self.menu = menu
        self.level = level
        self.size = Config.GRID_SIZES[level]
        self.total_pairs = (self.size * self.size) // 2

        self.cards = []
        self.flipped_cards = []
        self.matched_pairs = 0
        self.moves = 0
        self.wrong_guesses = 0
        self.hints_used = 0
        self.start_time = time.time()
        self.timer_running = True
        self.lock_flips = True

        root.title("Memory Match")
        root.configure(bg=Config.BG_COLOR)

        # header
        header = tk.Frame(root, bg=Config.HEADER_COLOR)
        header.pack(fill="x")

        self.timer_lbl = tk.Label(header, text="Time: 00:00",
                                  bg=Config.HEADER_COLOR,
                                  fg=Config.TIMER_COLOR)
        self.timer_lbl.pack(side="left", padx=10)

        self.moves_lbl = tk.Label(header, text="Moves: 0",
                                  bg=Config.HEADER_COLOR,
                                  fg=Config.TEXT_COLOR)
        self.moves_lbl.pack(side="left", padx=10)

        self.wrong_lbl = tk.Label(header, text="Wrong: 0",
                                  bg=Config.HEADER_COLOR,
                                  fg="red")
        self.wrong_lbl.pack(side="left", padx=10)

        # control buttons at top-right
        controls = tk.Frame(header, bg=Config.HEADER_COLOR)
        controls.pack(side="right", padx=10)

        self.hint_btn = tk.Button(controls, text="Hint", font=Config.BUTTON_FONT,
                                  bg="#FFBB00", fg="white", command=self.use_hint)
        self.hint_btn.pack(side="left", padx=5)
        self.auto_btn = tk.Button(controls, text="Auto Solve", font=Config.BUTTON_FONT,
                                  bg="#00FF7F", fg="white", command=self.auto_solve)
        self.auto_btn.pack(side="left", padx=5)
        self.restart_btn = tk.Button(controls, text="Restart", font=Config.BUTTON_FONT,
                                     bg="#FF4040", fg="white", command=self.restart_game)
        self.restart_btn.pack(side="left", padx=5)

        # grid
        grid = tk.Frame(root, bg=Config.BG_COLOR)
        grid.pack(expand=True, pady=20)

        values = Config.LEVEL_EMOJIS[level] * 2
        random.shuffle(values)

        for i in range(self.size):
            row = []
            for j in range(self.size):
                btn = tk.Button(grid, width=Config.CARD_WIDTH, height=Config.CARD_HEIGHT,
                                bg=Config.CARD_BACK_COLOR,
                                font=Config.CARD_FONT)
                btn.grid(row=i, column=j, padx=Config.GRID_PADX, pady=Config.GRID_PADY)
                row.append(Card(btn, values.pop(), self))
            self.cards.append(row)

        self.preview_all_cards()

        threading.Thread(target=self.update_timer, daemon=True).start()
        sound_manager.start_music()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    # Preview all cards
    def preview_all_cards(self):
        all_cards = [c for r in self.cards for c in r]
        for c in all_cards:
            c.reveal()
        self.root.after(5000, lambda: self.hide_all(all_cards))

    def hide_all(self, cards):
        for c in cards:
            c.hide()
        self.lock_flips = False

    # Match logic
    def check_match(self, card):
        self.flipped_cards.append(card)
        if len(self.flipped_cards) == 2:
            self.moves += 1
            self.moves_lbl.config(text=f"Moves: {self.moves}")
            c1, c2 = self.flipped_cards
            self.lock_flips = True
            if c1.value == c2.value:
                sound_manager.play_correct()
                c1.match()
                c2.match()
                self.matched_pairs += 1
                self.lock_flips = False
                if self.matched_pairs == self.total_pairs:
                    self.end_game()
            else:
                sound_manager.play_wrong()
                self.wrong_guesses += 1
                self.wrong_lbl.config(text=f"Wrong: {self.wrong_guesses}")
                self.root.after(Config.FLIP_DELAY, self.reset_flip)
            self.flipped_cards = []

    def reset_flip(self):
        for r in self.cards:
            for c in r:
                if c.flipped and not c.matched:
                    c.hide()
        self.lock_flips = False

    # Hint
    def use_hint(self):
        if self.lock_flips: return
        unmatched_pairs = {}
        for r in self.cards:
            for c in r:
                if not c.matched and not c.flipped:
                    unmatched_pairs.setdefault(c.value, []).append(c)
        hint_candidates = [v for v in unmatched_pairs.values() if len(v) == 2]
        if not hint_candidates:
            messagebox.showinfo("Hint", "No unmatched pairs left for hint!")
            return
        hint_pair = random.choice(hint_candidates)
        self.hints_used += 1
        self.lock_flips = True
        for card in hint_pair:
            card.reveal()
            sound_manager.play_click()
        self.root.after(Config.HINT_DELAY, lambda: [card.hide() for card in hint_pair])
        self.root.after(Config.HINT_DELAY, lambda: setattr(self, 'lock_flips', False))

    
    # Auto Solve
    def auto_solve(self):
        self.lock_flips = True
        unmatched_cards = [c for r in self.cards for c in r if not c.matched]
        value_to_cards = {}
        for card in unmatched_cards:
            value_to_cards.setdefault(card.value, []).append(card)
        solution_pairs = [v for v in value_to_cards.values() if len(v) == 2]

        def solve_step(idx=0):
            if idx >= len(solution_pairs):
                self.lock_flips = False
                if self.matched_pairs == self.total_pairs:
                    self.end_game()
                return
            c1, c2 = solution_pairs[idx]
            c1.reveal()
            sound_manager.play_click()
            self.root.after(500, lambda: (c2.reveal(), sound_manager.play_click()))
            self.root.after(1000, lambda: (c1.match(), c2.match(), setattr(self, 'matched_pairs', self.matched_pairs + 1)))
            self.root.after(1200, lambda: solve_step(idx + 1))

        solve_step()


    # Timer
    def update_timer(self):
        while self.timer_running:
            t = int(time.time() - self.start_time)
            m, s = divmod(t, 60)
            self.timer_lbl.config(text=f"Time: {m:02d}:{s:02d}")
            time.sleep(1)

    # End game summary
    def end_game(self):
        self.timer_running = False
        self.lock_flips = True
        sound_manager.stop_music()
        elapsed = int(time.time() - self.start_time)
        minutes, seconds = divmod(elapsed, 60)
        score = max(0, int(self.total_pairs * 50 - self.wrong_guesses * 15 - elapsed - self.hints_used * 5))

        result_window = tk.Toplevel(self.root)
        result_window.title("Game Over")
        result_window.geometry("450x350")
        result_window.configure(bg=Config.BG_COLOR)
        result_window.transient(self.root)

        tk.Label(result_window, text="🏆 GAME COMPLETE! 🏆",
                 font=Config.TITLE_FONT,
                 bg=Config.BG_COLOR,
                 fg=Config.MATCHED_COLOR).pack(pady=20)

        tk.Label(result_window, text=f"Time: {minutes:02d}:{seconds:02d}",
                 font=Config.LABEL_FONT,
                 bg=Config.BG_COLOR, fg=Config.TEXT_COLOR).pack()
        tk.Label(result_window, text=f"Moves: {self.moves}",
                 font=Config.LABEL_FONT,
                 bg=Config.BG_COLOR, fg=Config.TEXT_COLOR).pack()
        tk.Label(result_window, text=f"Wrong Moves: {self.wrong_guesses}",
                 font=Config.LABEL_FONT,
                 bg=Config.BG_COLOR, fg=Config.TEXT_COLOR).pack()
        tk.Label(result_window, text=f"Hints Used: {self.hints_used}",
                 font=Config.LABEL_FONT,
                 bg=Config.BG_COLOR, fg=Config.TEXT_COLOR).pack()
        tk.Label(result_window, text=f"Final Score: {score}",
                 font=Config.LABEL_FONT + ("bold",),
                 bg=Config.BG_COLOR, fg=Config.TIMER_COLOR).pack(pady=10)

        btn_frame = tk.Frame(result_window, bg=Config.BG_COLOR)
        btn_frame.pack(pady=20)
        tk.Button(btn_frame, text="Play Again", font=Config.BUTTON_FONT,
                  bg="#00A9FF", fg="white",
                  command=lambda: [result_window.destroy(), self.restart_game()]).pack(side="left", padx=10)
        tk.Button(btn_frame, text="Exit", font=Config.BUTTON_FONT,
                  bg="#FF4040", fg="white", command=self.root.destroy).pack(side="right", padx=10)

    # Restart game
    def restart_game(self):
        self.timer_running = False
        sound_manager.stop_music()

        self.root.destroy()

        # Restart the same level
        Game(tk.Toplevel(self.menu), self.level, None, self.menu)


    # Close window
    def on_close(self):
        self.timer_running = False
        sound_manager.stop_music()
        self.root.destroy()
        self.menu.deiconify()

# Run
if __name__ == "__main__":
    root = tk.Tk()
    Menu(root)
    root.mainloop()

