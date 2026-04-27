# !!!! Find ReadMe to understand what is going on and how things work !!!


import pygame
import pyttsx3
import os
import string
import random
import time
import json
import requests
import threading
import queue

class Config:
    def __init__(self, filepath="config.json"):
        self.filepath = filepath
        self.data = {
            "screen_width": 1920,
            "screen_height": 1080,
            "image_folder": "sign_images",
            "data_file": "student_progress.json",
            "telegram_token": "get telegram token and fill it here",
            "chat_id": "chart id can be taken from telegram",
            "tts_rate": 150,
            "target_image_size": [1280, 720]
        }
        self.load()

    def load(self):
        if os.path.exists(self.filepath):
            with open(self.filepath, "r") as f:
                self.data.update(json.load(f))

    def __getitem__(self, key):
        return self.data.get(key)

# Text To Speech
class TTSManager:
    def __init__(self, rate=150):
        self.rate = rate
        self.queue = queue.Queue()
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def _run(self):
        engine = pyttsx3.init()
        engine.setProperty('rate', self.rate)
        while True:
            text = self.queue.get()
            if text is None: break
            engine.say(text)
            engine.runAndWait()
            self.queue.task_done()

    def speak(self, text):
        self.queue.put(text)

    def wait(self):
        self.queue.join()

class AssetManager:
    def __init__(self, folder, target_size=(1280, 720)):
        self.folder = folder
        self.target_size = target_size
        self.images = {}

    def load_images(self):
        print("Loading assets...")
        missing = []
        for letter in string.ascii_uppercase:
            path = os.path.join(self.folder, f"{letter}.jpg")
            if os.path.exists(path):
                try:
                    img = pygame.image.load(path).convert()
                    self.images[letter] = pygame.transform.scale(img, self.target_size)
                except pygame.error as e:
                    print(f"Could not load image {path}: {e}")
                    missing.append(letter)
            else:
                missing.append(letter)

        print(f"Loaded {len(self.images)} images.")
        if missing:
            print(f"Warning: Missing images for letters: {', '.join(missing)}")

    def get_image(self, letter):
        return self.images.get(letter.upper())

class SignLanguageApp:
    def __init__(self, config):
        self.config = config
        self.pygame_init()
        self.tts = TTSManager(rate=self.config["tts_rate"])
        self.assets = AssetManager(self.config["image_folder"], tuple(self.config["target_image_size"]))
        self.data_file = self.config["data_file"]
        self.font = pygame.font.SysFont(None, 48)

    def pygame_init(self):
        pygame.init()
        self.screen = pygame.display.set_mode((self.config["screen_width"], self.config["screen_height"]))
        pygame.display.set_caption("Sign Language Game")

    def load_data(self):
        if os.path.exists(self.data_file):
            with open(self.data_file, "r") as f:
                return json.load(f)
        return {}

    def save_data(self, data):
        with open(self.data_file, "w") as f:
            json.dump(data, f, indent=4)

    def pygame_login(self):
        input_text = ""
        while True:
            self.screen.fill((0, 0, 0))
            prompt = self.font.render("Enter your name and press ENTER:", True, (255, 255, 255))
            user_input_surface = self.font.render(input_text, True, (0, 255, 0))
            self.screen.blit(prompt, (50, 200))
            self.screen.blit(user_input_surface, (50, 300))
            pygame.display.flip()

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    exit()
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_RETURN:
                        name = input_text.strip().lower()
                        if name: return name
                    elif event.key == pygame.K_BACKSPACE:
                        input_text = input_text[:-1]
                    elif event.key == pygame.K_ESCAPE:
                        pygame.quit()
                        exit()
                    else:
                        if event.unicode.isprintable():
                            input_text += event.unicode

    def login(self):
        name = self.pygame_login()
        data = self.load_data()
        if name not in data:
            data[name] = {ch: {"correct": 0, "wrong": 0} for ch in string.ascii_lowercase}
            self.save_data(data)
        return name

    def display_feedback(self, message, color=(0, 255, 0)):
        self.screen.fill((0, 0, 0))
        text = self.font.render(message, True, color)
        self.screen.blit(text, (100, 180))
        pygame.display.flip()
        time.sleep(1)

    def show_and_speak(self, letter):
        self.screen.fill((0, 0, 0))
        image = self.assets.get_image(letter)
        if image:
            self.screen.blit(image, (0, 0))
        else:
            text = self.font.render(f"No image for {letter.upper()}", True, (255, 0, 0))
            self.screen.blit(text, (50, 180))
        pygame.display.flip()
        self.tts.speak(f"Press the letter {letter.upper()}")

    def choose_letter(self, student_data):
        letters = list(string.ascii_lowercase)
        weights = [max(0.1, 1 + student_data[ch]["wrong"] - 0.3 * student_data[ch]["correct"]) for ch in letters]
        return random.choices(letters, weights=weights, k=1)[0]

    def game_loop(self, student_name):
        data = self.load_data()
        student_data = data[student_name]
        current_letter = self.choose_letter(student_data)
        self.show_and_speak(current_letter)

        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT: return "quit"
                elif event.type == pygame.KEYDOWN:
                    key_name = pygame.key.name(event.key).lower()
                    if key_name == current_letter:
                        student_data[current_letter]["correct"] += 1
                        self.display_feedback("Correct!", (0, 255, 0))
                        current_letter = self.choose_letter(student_data)
                        self.show_and_speak(current_letter)
                    elif key_name == "escape":
                        self.save_data(data)
                        return "menu"
                    elif key_name in string.ascii_lowercase:
                        student_data[current_letter]["wrong"] += 1
                        self.display_feedback("Try again!", (255, 0, 0))

    def speak_and_show(self, letter):
        self.tts.speak(f"{letter.lower()}")
        image = self.assets.get_image(letter)
        self.screen.fill((0, 0, 0))
        if image:
            self.screen.blit(image, (0, 0))
        else:
            text = self.font.render(f"No image for {letter.upper()}", True, (255, 0, 0))
            self.screen.blit(text, (50, 180))
        pygame.display.flip()

    def keyboard_to_sign_mode(self):
        self.screen.fill((0, 0, 0))
        pygame.display.flip()
        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT: return "quit"
                elif event.type == pygame.KEYDOWN:
                    key_name = pygame.key.name(event.key).lower()
                    if key_name == "escape": return "menu"
                    elif key_name in string.ascii_lowercase:
                        self.speak_and_show(key_name)

    def type_to_sign_mode(self):
        input_text = ""
        prompt_text = "Type your sentence and press ENTER"
        while True:
            self.screen.fill((0, 0, 0))
            prompt = self.font.render(prompt_text, True, (255, 255, 255))
            self.screen.blit(prompt, (50, 100))
            typed_surface = self.font.render(input_text, True, (0, 255, 0))
            self.screen.blit(typed_surface, (50, 200))
            pygame.display.flip()

            for event in pygame.event.get():
                if event.type == pygame.QUIT: return "quit"
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_RETURN:
                        if input_text.strip():
                            self.animate_sentence(input_text.strip())
                            input_text = ""
                    elif event.key == pygame.K_BACKSPACE:
                        input_text = input_text[:-1]
                    elif event.key == pygame.K_ESCAPE:
                        return "menu"
                    else:
                        if event.unicode.isprintable():
                            input_text += event.unicode

    def animate_sentence(self, sentence):
        words = sentence.lower().split()
        for word in words:
            for letter in word:
                if letter in string.ascii_lowercase:
                    image = self.assets.get_image(letter)
                    self.screen.fill((0, 0, 0))
                    if image:
                        self.screen.blit(image, (0, 0))
                    else:
                        text = self.font.render(f"No image for {letter.upper()}", True, (255, 0, 0))
                        self.screen.blit(text, (50, 180))
                    pygame.display.flip()
                    self.tts.speak(letter)
                    start_time = time.time()
                    while time.time() - start_time < 0.4:
                        pygame.event.pump()
                        time.sleep(0.01)
            self.tts.speak(word)
            start_time = time.time()
            while time.time() - start_time < 1.0:
                pygame.event.pump()
                time.sleep(0.01)
        self.screen.fill((0, 0, 0))
        pygame.display.flip()

    def main_menu(self):
        while True:
            self.screen.fill((0, 0, 0))
            text = self.font.render("Press F1=Basic | F2=Game | F3=Advance | ESC=Quit", True, (255, 255, 255))
            self.screen.blit(text, (50, 300))
            pygame.display.flip()

            for event in pygame.event.get():
                if event.type == pygame.QUIT: return "quit"
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_F1: return "live"
                    elif event.key == pygame.K_F2: return "game"
                    elif event.key == pygame.K_F3: return "type"
                    elif event.key == pygame.K_ESCAPE: return "quit"

    def run(self):
        self.assets.load_images()
        student_name = self.login()
        current_mode = "menu"
        while current_mode != "quit":
            if current_mode == "menu":
                current_mode = self.main_menu()
            elif current_mode == "game":
                current_mode = self.game_loop(student_name)
            elif current_mode == "type":
                current_mode = self.type_to_sign_mode()
            elif current_mode == "live":
                current_mode = self.keyboard_to_sign_mode()

        report = self.generate_report(student_name)
        self.send_telegram(report)
        pygame.quit()

    def generate_report(self, student_name):
        data = self.load_data()
        if student_name not in data: return "No data."
        s_data = data[student_name]
        report = [f"📊 *Progress Report for {student_name.capitalize()}*"]
        total_c, total_w = 0, 0
        most_wrong, max_w = None, -1
        for letter, stats in s_data.items():
            c, w = stats["correct"], stats["wrong"]
            total_c += c; total_w += w
            if w > max_w: max_w = w; most_wrong = letter
            acc = f"{(c/(c+w)*100):.1f}%" if (c+w) > 0 else "N/A"
            report.append(f"🔠 {letter.upper()}: ✅ {c} ❌ {w} 🎯 {acc}")
        total = total_c + total_w
        report.append(f"\n📈 Total: {total} | Accuracy: {(total_c/total*100):.1f}%" if total else "\nNo attempts.")
        if most_wrong: report.append(f"⚠️ Focus on: *{most_wrong.upper()}*")
        return "\n".join(report)

    def send_telegram(self, text):
        token = self.config["telegram_token"]
        chat_id = self.config["chat_id"]
        if not token or token == "get telegram token and fill it here":
            print("Telegram token not set, skipping report.")
            return

        url = f"https://api.telegram.org/bot{token}/sendMessage"
        payload = {"chat_id": chat_id, "text": text, "parse_mode": "Markdown"}

        try:
            response = requests.post(url, data=payload, timeout=10)
            response.raise_for_status()
            print("Report sent successfully.")
        except requests.exceptions.RequestException as e:
            print(f"Failed to send Telegram report: {e}")
        except Exception as e:
            print(f"An unexpected error occurred while sending report: {e}")

if __name__ == "__main__":
    config = Config()
    app = SignLanguageApp(config)
    app.run()
