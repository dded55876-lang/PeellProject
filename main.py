import threading
import queue

import customtkinter as ctk

from tkinter import messagebox

from database import Database
from assistant import DraftAssistant, POSITION_ROLES
from gsi import game_state, start_server, create_config


ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


BG = "#0B1018"
PANEL = "#151D2A"
CARD = "#1B2637"

TEXT = "#F1F5F9"
MUTED = "#93A4BE"

GREEN = "#36E39A"
RED = "#FF5263"
GOLD = "#FFD166"
BLUE = "#5198FF"


class Dota2Helper(ctk.CTk):

    def __init__(self):

        super().__init__()

        self.title("Dota2Helper • v1.0")

        self.geometry("1100x780")
        self.minsize(900, 680)

        self.configure(fg_color=BG)

        self.db = Database()
        self.assistant = DraftAssistant(self.db)

        self.allies = []
        self.enemies = []

        self.events = queue.Queue()

        self.database_ready = False
        self.build_request_id = 0

        self.create_header()
        self.create_tabs()

        self.create_live_tab()
        self.create_draft_tab()
        self.create_build_tab()
        self.create_settings_tab()

        self.config_path = create_config()

        try:
            self.server = start_server()

        except OSError as error:

            self.server = None

            messagebox.showerror(
                "Ошибка GSI",
                f"Не удалось запустить сервер:\n{error}"
            )

        threading.Thread(
            target=self.load_database,
            daemon=True
        ).start()

        self.after(100, self.process_events)
        self.after(250, self.update_live)

    # ------------------------------------
    # VISUAL ASSETS
    # ------------------------------------

    def load_game_icon(self, kind, internal_name, size=(58, 42)):
        from PIL import Image
        from io import BytesIO
        import requests
        key = (kind, internal_name, size)
        if not hasattr(self, '_image_cache'):
            self._image_cache = {}
        if key in self._image_cache:
            return self._image_cache[key]
        name = (internal_name or '').replace('npc_dota_hero_', '').removeprefix('item_')
        folder = 'heroes' if kind == 'hero' else 'items'
        # Dota 2 React assets use the plain internal name (no "_full" suffix).
        # Try both Steam CDN hostnames because availability can vary by network.
        urls = [
            f'https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/{folder}/{name}.png',
            f'https://cdn.steamstatic.com/apps/dota2/images/dota_react/{folder}/{name}.png',
        ]
        for url in urls:
            try:
                response = requests.get(
                    url,
                    timeout=8,
                    headers={"User-Agent": "Dota2Helper/1.1"}
                )
                response.raise_for_status()
                image = Image.open(BytesIO(response.content)).convert('RGBA')
                icon = ctk.CTkImage(light_image=image, dark_image=image, size=size)
                self._image_cache[key] = icon
                return icon
            except Exception as error:
                print(f'Не удалось загрузить иконку {kind}/{name} с {url}: {error}')

        # Do not cache failures: a temporary network error should be retried later.
        return None

    def render_hero_cards(self, parent, names, color):
        for child in parent.winfo_children():
            child.destroy()
        for name in names:
            hero = self.db.get_hero(name)
            if not hero:
                continue
            card = ctk.CTkFrame(parent, fg_color=CARD, corner_radius=10)
            card.pack(side='left', padx=5, pady=4)
            icon = self.load_game_icon('hero', hero.get('name'), (76, 48))
            if icon:
                ctk.CTkLabel(card, text='', image=icon).pack(padx=5, pady=(5, 2))
            ctk.CTkLabel(card, text=name, text_color=color, font=('Segoe UI', 10, 'bold')).pack(padx=5, pady=(0, 5))

    def render_item_icons(self, parent, items):
        for child in parent.winfo_children():
            child.destroy()
        for internal in items:
            if not internal:
                continue
            icon = self.load_game_icon('item', internal, (48, 36))
            tile = ctk.CTkFrame(parent, fg_color=CARD, corner_radius=8)
            tile.pack(side='left', padx=4, pady=4)
            if icon:
                ctk.CTkLabel(tile, text='', image=icon).pack(padx=3, pady=(4, 0))
            ctk.CTkLabel(tile, text=self.db.item_name(internal), text_color=TEXT, font=('Segoe UI', 9), wraplength=74).pack(padx=3, pady=(2, 4))

    # ------------------------------------
    # HEADER
    # ------------------------------------

    def create_header(self):

        header = ctk.CTkFrame(
            self,
            fg_color=PANEL,
            corner_radius=12
        )

        header.pack(
            fill="x",
            padx=16,
            pady=(16, 8)
        )

        ctk.CTkLabel(
            header,
            text="DOTA2HELPER",
            text_color=TEXT,
            font=("Segoe UI", 25, "bold")
        ).pack(
            side="left",
            padx=20,
            pady=15
        )

        self.connection_label = ctk.CTkLabel(
            header,
            text="● Ожидание Dota 2",
            text_color=RED,
            font=("Segoe UI", 14, "bold")
        )

        self.connection_label.pack(
            side="right",
            padx=20
        )

        self.database_label = ctk.CTkLabel(
            header,
            text="Загрузка базы...",
            text_color=MUTED
        )

        self.database_label.pack(
            side="right",
            padx=12
        )

    # ------------------------------------
    # TABS
    # ------------------------------------

    def create_tabs(self):

        self.tabs = ctk.CTkTabview(
            self,
            fg_color=PANEL,
            segmented_button_selected_color="#2563EB"
        )

        self.tabs.pack(
            fill="both",
            expand=True,
            padx=16,
            pady=(0, 16)
        )

        self.live = self.tabs.add("LIVE GAME")
        self.draft = self.tabs.add("DRAFT HELPER")
        self.build = self.tabs.add("BUILD HELPER")
        self.settings = self.tabs.add("НАСТРОЙКИ")

    # ------------------------------------
    # DATABASE
    # ------------------------------------

    def load_database(self):

        try:

            self.db.load()

            self.events.put(
                ("database_loaded", None)
            )

        except Exception as error:

            self.events.put(
                ("database_error", str(error))
            )

    def process_events(self):

        try:

            while True:

                event, data = self.events.get_nowait()

                if event == "database_loaded":

                    self.database_ready = True

                    heroes = self.db.hero_names()

                    self.hero_select.configure(
                        values=heroes
                    )

                    self.build_select.configure(
                        values=heroes
                    )

                    if heroes:

                        self.hero_select.set(heroes[0])
                        self.build_select.set(heroes[0])

                    self.database_label.configure(
                        text=f"Героев: {len(heroes)}",
                        text_color=GREEN
                    )

                elif event == "database_error":

                    self.database_label.configure(
                        text="Ошибка загрузки базы",
                        text_color=RED
                    )

                    messagebox.showerror(
                        "Ошибка базы данных",
                        data
                    )

                elif event == "build_loaded":

                    request_id, result = data

                    if request_id == self.build_request_id:

                        self.show_build(result)

                elif event == "build_error":

                    request_id, error = data

                    if request_id == self.build_request_id:

                        self.set_text(
                            self.build_output,
                            f"Ошибка получения сборки:\n{error}"
                        )

        except queue.Empty:
            pass

        self.after(100, self.process_events)

    # ------------------------------------
    # LIVE GAME
    # ------------------------------------

    def create_live_tab(self):

        top = ctk.CTkFrame(
            self.live,
            fg_color="transparent"
        )

        top.pack(
            fill="x",
            padx=15,
            pady=10
        )

        self.hero_label = ctk.CTkLabel(
            top,
            text="Ожидание начала матча",
            font=("Segoe UI", 26, "bold"),
            text_color=TEXT
        )

        self.hero_label.pack(side="left")

        self.timer_label = ctk.CTkLabel(
            top,
            text="00:00",
            font=("Consolas", 25, "bold"),
            text_color=BLUE
        )

        self.timer_label.pack(side="right")

        stats_frame = ctk.CTkFrame(
            self.live,
            fg_color="transparent"
        )

        stats_frame.pack(
            fill="x",
            padx=8,
            pady=10
        )

        stats_frame.grid_columnconfigure(0, weight=1)
        stats_frame.grid_columnconfigure(1, weight=1)

        self.networth_label = self.create_stat_card(
            stats_frame,
            "NET WORTH",
            "—",
            GOLD,
            0,
            0
        )

        self.gold_label = self.create_stat_card(
            stats_frame,
            "ДОСТУПНОЕ ЗОЛОТО",
            "—",
            GREEN,
            0,
            1
        )

        self.kda_label = self.create_stat_card(
            stats_frame,
            "K / D / A",
            "—",
            TEXT,
            1,
            0
        )

        self.level_label = self.create_stat_card(
            stats_frame,
            "УРОВЕНЬ",
            "—",
            BLUE,
            1,
            1
        )

        self.last_hits_label = self.create_stat_card(
            stats_frame,
            "LAST HITS",
            "—",
            GREEN,
            2,
            0
        )

        self.denies_label = self.create_stat_card(
            stats_frame,
            "DENIES",
            "—",
            RED,
            2,
            1
        )

        self.networth_source = ctk.CTkLabel(
            self.live,
            text="Источник Net Worth: ожидание данных",
            text_color=MUTED
        )

        self.networth_source.pack(
            anchor="w",
            padx=16,
            pady=5
        )

        ctk.CTkLabel(
            self.live,
            text="ИНВЕНТАРЬ",
            font=("Segoe UI", 16, "bold")
        ).pack(
            anchor="w",
            padx=16,
            pady=(12, 5)
        )

        self.inventory_label = ctk.CTkFrame(self.live, fg_color="transparent")
        self.inventory_label.pack(anchor="w", padx=12, pady=6, fill="x")
        self.live_hero_art = ctk.CTkLabel(top, text="", width=88, height=58)
        self.live_hero_art.pack(side="left", padx=(0, 12))

    def create_stat_card(
        self,
        parent,
        title,
        value,
        color,
        row,
        column
    ):

        frame = ctk.CTkFrame(
            parent,
            fg_color=CARD,
            corner_radius=14
        )

        frame.grid(
            row=row,
            column=column,
            sticky="nsew",
            padx=7,
            pady=7
        )

        ctk.CTkLabel(
            frame,
            text=title,
            text_color=MUTED,
            font=("Segoe UI", 13, "bold")
        ).pack(
            pady=(12, 2)
        )

        label = ctk.CTkLabel(
            frame,
            text=value,
            text_color=color,
            font=("Segoe UI", 29, "bold")
        )

        label.pack(
            pady=(2, 12)
        )

        return label

    def update_live(self):

        try:

            if not game_state.connected():

                self.connection_label.configure(
                    text="● Ожидание Dota 2",
                    text_color=RED
                )

                return

            self.connection_label.configure(
                text="● CONNECTED",
                text_color=GREEN
            )

            data = game_state.get()

            player = data.get("player") or {}
            hero = data.get("hero") or {}
            game_map = data.get("map") or {}
            items = data.get("items") or {}

            internal_name = hero.get("name", "")

            if not internal_name:

                self.hero_label.configure(
                    text="Ожидание начала матча"
                )

                for label in [
                    self.networth_label,
                    self.gold_label,
                    self.kda_label,
                    self.level_label,
                    self.last_hits_label,
                    self.denies_label
                ]:
                    label.configure(text="—")

                for child in self.inventory_label.winfo_children():
                    child.destroy()

                self.networth_source.configure(
                    text="Источник Net Worth: ожидание данных"
                )

                return

            hero_name = self.db.hero_display_name(
                internal_name
            )

            self.hero_label.configure(text=hero_name)
            hero_icon = self.load_game_icon("hero", internal_name, (112, 64))
            if hero_icon:
                self.live_hero_art.configure(image=hero_icon, text="")

            seconds = int(
                game_map.get(
                    "clock_time",
                    game_map.get("game_time", 0)
                ) or 0
            )

            sign = "-" if seconds < 0 else ""

            minutes, remaining = divmod(
                abs(seconds),
                60
            )

            self.timer_label.configure(
                text=f"{sign}{minutes:02}:{remaining:02}"
            )

            gold = player.get("gold")

            if gold is not None:

                self.gold_label.configure(
                    text=f"{gold:,}".replace(",", " ")
                )

            else:

                self.gold_label.configure(text="—")

            networth = player.get("net_worth")

            if networth is None:
                networth = player.get("networth")

            inventory_cost = 0
            inventory_names = []
            inventory_internal = []

            for slot, item in items.items():

                if not isinstance(item, dict):
                    continue

                item_name = item.get("name", "")

                if item_name in [
                    "",
                    "empty",
                    "item_empty"
                ]:
                    continue

                if not slot.startswith(
                    ("slot", "stash")
                ):
                    continue

                inventory_cost += self.db.item_cost(
                    item_name
                )

                inventory_names.append(self.db.item_name(item_name))
                inventory_internal.append(item_name)

            if networth is not None:

                formatted = f"{networth:,}".replace(",", " ")

                self.networth_label.configure(
                    text=formatted
                )

                self.networth_source.configure(
                    text="Источник Net Worth: данные GSI",
                    text_color=GREEN
                )

            elif (
                self.database_ready
                and gold is not None
                and items
            ):

                estimated = gold + inventory_cost

                formatted = f"{estimated:,}".replace(",", " ")

                self.networth_label.configure(
                    text=f"≈ {formatted}"
                )

                self.networth_source.configure(
                    text=(
                        "Оценка: золото + стоимость видимых "
                        "предметов. Может отличаться от игры."
                    ),
                    text_color=GOLD
                )

            else:

                self.networth_label.configure(
                    text="—"
                )

                self.networth_source.configure(
                    text="Недостаточно данных для расчёта",
                    text_color=MUTED
                )

            kills = player.get("kills", 0)
            deaths = player.get("deaths", 0)
            assists = player.get("assists", 0)

            self.kda_label.configure(
                text=f"{kills} / {deaths} / {assists}"
            )

            self.level_label.configure(
                text=str(hero.get("level", 0))
            )

            self.last_hits_label.configure(
                text=str(player.get("last_hits", 0))
            )

            self.denies_label.configure(
                text=str(player.get("denies", 0))
            )

            inventory_key = tuple(inventory_internal)
            if getattr(self, "_last_inventory_icons", None) != inventory_key:
                self._last_inventory_icons = inventory_key
                self.render_item_icons(self.inventory_label, inventory_internal)
                if not inventory_internal:
                    ctk.CTkLabel(self.inventory_label, text="Инвентарь пуст", text_color=MUTED).pack(anchor="w")

        except Exception as error:

            print("Ошибка обновления GSI:", error)

        finally:

            self.after(250, self.update_live)

    # ------------------------------------
    # DRAFT HELPER
    # ------------------------------------

    def create_draft_tab(self):

        controls = ctk.CTkFrame(
            self.draft,
            fg_color=CARD
        )

        controls.pack(
            fill="x",
            padx=12,
            pady=12
        )

        self.hero_select = ctk.CTkComboBox(
            controls,
            values=["Загрузка..."],
            width=210
        )

        self.hero_select.pack(
            side="left",
            padx=10,
            pady=12
        )

        ctk.CTkButton(
            controls,
            text="+ Союзник",
            fg_color="#15805A",
            hover_color="#126947",
            command=lambda: self.add_hero("ally"),
            width=115
        ).pack(
            side="left",
            padx=5
        )

        ctk.CTkButton(
            controls,
            text="+ Противник",
            fg_color="#B9384A",
            hover_color="#902C3B",
            command=lambda: self.add_hero("enemy"),
            width=125
        ).pack(
            side="left",
            padx=5
        )

        self.position_select = ctk.CTkComboBox(
            controls,
            values=list(POSITION_ROLES.keys()),
            state="readonly",
            width=170
        )

        self.position_select.set("Любая")

        self.position_select.pack(
            side="left",
            padx=10
        )

        ctk.CTkButton(
            controls,
            text="Сброс",
            command=self.clear_draft,
            fg_color="#475569",
            width=80
        ).pack(
            side="right",
            padx=10
        )

        ctk.CTkLabel(self.draft, text="СОЮЗНИКИ", text_color=GREEN, font=("Segoe UI", 14, "bold")).pack(anchor="w", padx=16, pady=(10, 0))
        self.allies_label = ctk.CTkFrame(self.draft, fg_color="transparent")
        self.allies_label.pack(anchor="w", padx=12, fill="x")
        ctk.CTkLabel(self.draft, text="ПРОТИВНИКИ", text_color=RED, font=("Segoe UI", 14, "bold")).pack(anchor="w", padx=16, pady=(10, 0))
        self.enemies_label = ctk.CTkFrame(self.draft, fg_color="transparent")
        self.enemies_label.pack(anchor="w", padx=12, fill="x")

        ctk.CTkButton(
            self.draft,
            text="ПРОАНАЛИЗИРОВАТЬ ДРАФТ",
            command=self.analyze_draft,
            height=42,
            font=("Segoe UI", 15, "bold")
        ).pack(
            fill="x",
            padx=16,
            pady=12
        )

        self.draft_output = ctk.CTkTextbox(
            self.draft,
            fg_color=BG,
            text_color=TEXT,
            font=("Segoe UI", 15),
            wrap="word"
        )

        self.draft_output.pack(
            fill="both",
            expand=True,
            padx=16,
            pady=10
        )

        self.set_text(
            self.draft_output,
            "Добавьте героев своей и вражеской команды.\n"
            "Выберите позицию и нажмите анализ."
        )

    def add_hero(self, team):

        name = self.hero_select.get()

        if not self.db.get_hero(name):

            messagebox.showwarning(
                "Ошибка",
                "Выберите героя из списка."
            )

            return

        if name in self.allies or name in self.enemies:

            messagebox.showwarning(
                "Ошибка",
                "Этот герой уже выбран."
            )

            return

        target = (
            self.allies
            if team == "ally"
            else self.enemies
        )

        if len(target) >= 5:

            messagebox.showwarning(
                "Ошибка",
                "В команде уже пять героев."
            )

            return

        target.append(name)

        self.update_draft_labels()

    def update_draft_labels(self):

        self.render_hero_cards(self.allies_label, self.allies, GREEN)
        self.render_hero_cards(self.enemies_label, self.enemies, RED)

    def clear_draft(self):

        self.allies.clear()
        self.enemies.clear()

        self.update_draft_labels()

        self.set_text(
            self.draft_output,
            "Драфт очищен."
        )

    def analyze_draft(self):

        if not self.database_ready:
            return

        if len(self.allies) >= 5:

            messagebox.showinfo(
                "Драфт",
                "В вашей команде уже пять героев."
            )

            return

        position = self.position_select.get()

        results = self.assistant.recommend(
            self.allies,
            self.enemies,
            position
        )

        text = "ЛУЧШИЕ ГЕРОИ ДЛЯ ВЫБОРА\n\n"

        for index, result in enumerate(results, 1):

            text += (
                f"{index}. {result['hero']}  "
                f"|  {result['score']} баллов\n"
            )

            for reason in result["reasons"]:

                text += f"    • {reason}\n"

            text += "\n"

        items = self.assistant.recommend_items(
            self.enemies
        )

        if items:

            text += "\nСИТУАЦИОННЫЕ ПРЕДМЕТЫ\n\n"

            for item, enemies in items:

                text += (
                    f"• {item} — против "
                    f"{', '.join(enemies)}\n"
                )

        self.set_text(
            self.draft_output,
            text
        )

    # ------------------------------------
    # BUILD HELPER
    # ------------------------------------

    def create_build_tab(self):

        controls = ctk.CTkFrame(
            self.build,
            fg_color=CARD
        )

        controls.pack(
            fill="x",
            padx=12,
            pady=12
        )

        self.build_select = ctk.CTkComboBox(
            controls,
            values=["Загрузка..."],
            width=230
        )

        self.build_select.pack(
            side="left",
            padx=12,
            pady=12
        )

        ctk.CTkButton(
            controls,
            text="Получить сборку",
            command=self.load_build
        ).pack(
            side="left",
            padx=8
        )

        ctk.CTkButton(
            controls,
            text="Мой текущий герой",
            command=self.current_hero_build,
            fg_color="#15805A"
        ).pack(
            side="left",
            padx=8
        )

        self.build_visual = ctk.CTkScrollableFrame(self.build, fg_color=BG, corner_radius=12)
        self.build_visual.pack(fill="both", expand=True, padx=16, pady=(12, 4))
        self.build_output = ctk.CTkTextbox(self.build, fg_color=BG, font=("Segoe UI", 13), text_color=MUTED, wrap="word", height=100)
        self.build_output.pack(fill="x", padx=16, pady=(4, 12))

        self.set_text(
            self.build_output,
            "Выберите героя для получения популярных предметов."
        )

    def current_hero_build(self):

        if not game_state.connected():

            messagebox.showinfo(
                "Dota 2",
                "Нет подключения к игре."
            )

            return

        data = game_state.get()

        hero = data.get("hero") or {}

        internal_name = hero.get("name", "")

        name = self.db.hero_display_name(
            internal_name
        )

        if not self.db.get_hero(name):

            messagebox.showinfo(
                "Dota 2",
                "Герой пока не определён."
            )

            return

        self.build_select.set(name)

        self.load_build()

    def load_build(self):

        name = self.build_select.get()

        hero = self.db.get_hero(name)

        if not hero:

            messagebox.showwarning(
                "Ошибка",
                "Выберите героя."
            )

            return

        self.build_request_id += 1

        request_id = self.build_request_id

        self.set_text(
            self.build_output,
            "Загрузка статистики OpenDota..."
        )

        threading.Thread(
            target=self.fetch_build,
            args=(hero, request_id),
            daemon=True
        ).start()

    def fetch_build(self, hero, request_id):

        try:

            data = self.db.get_build(
                hero["id"]
            )

            result = {
                "hero": hero["localized_name"],
                "data": data
            }

            self.events.put(
                (
                    "build_loaded",
                    (request_id, result)
                )
            )

        except Exception as error:

            self.events.put(
                (
                    "build_error",
                    (request_id, str(error))
                )
            )

    def show_build(self, result):

        hero_name = result["hero"]
        data = result["data"]

        for child in self.build_visual.winfo_children():
            child.destroy()

        ctk.CTkLabel(
            self.build_visual,
            text="РЕКОМЕНДОВАННАЯ СБОРКА  •  " + hero_name.upper(),
            text_color=TEXT,
            font=("Segoe UI", 20, "bold")
        ).pack(anchor="w", padx=10, pady=(10, 14))

        stages = {
            "start_game_items": "СТАРТОВЫЕ ПРЕДМЕТЫ",
            "early_game_items": "РАННЯЯ ИГРА",
            "mid_game_items": "СРЕДНЯЯ ИГРА",
            "late_game_items": "ПОЗДНЯЯ ИГРА"
        }

        for stage, title in stages.items():
            items = self.db.popular_items(data, stage)
            section = ctk.CTkFrame(self.build_visual, fg_color=CARD, corner_radius=12)
            section.pack(fill="x", padx=8, pady=6)
            ctk.CTkLabel(section, text=title, text_color=GOLD,
                         font=("Segoe UI", 13, "bold")).pack(anchor="w", padx=12, pady=(10, 4))
            row = ctk.CTkFrame(section, fg_color="transparent")
            row.pack(anchor="w", padx=8, pady=(2, 10))
            if not items:
                ctk.CTkLabel(row, text="Недостаточно статистики", text_color=MUTED).pack(anchor="w")
            for item in items:
                internal = next((key for key, value in self.db.items.items()
                                 if value.get("dname") == item["name"]), None)
                tile = ctk.CTkFrame(row, fg_color=BG, corner_radius=9)
                tile.pack(side="left", padx=4, pady=3)
                icon = self.load_game_icon("item", "item_" + internal if internal else "", (58, 44))
                if icon:
                    ctk.CTkLabel(tile, text="", image=icon).pack(padx=5, pady=(5, 1))
                ctk.CTkLabel(tile, text=item["name"], text_color=TEXT,
                             font=("Segoe UI", 9, "bold"), wraplength=82).pack(padx=5, pady=1)
                ctk.CTkLabel(tile, text=str(item["cost"]) + " gold",
                             text_color=GOLD, font=("Segoe UI", 9)).pack(padx=5, pady=(0, 5))

        counters = self.assistant.recommend_items(self.enemies)
        if counters:
            section = ctk.CTkFrame(self.build_visual, fg_color=CARD, corner_radius=12)
            section.pack(fill="x", padx=8, pady=6)
            ctk.CTkLabel(section, text="СИТУАЦИОННЫЕ ПРЕДМЕТЫ",
                         text_color=RED, font=("Segoe UI", 13, "bold")).pack(anchor="w", padx=12, pady=8)
            row = ctk.CTkFrame(section, fg_color="transparent")
            row.pack(anchor="w", padx=8, pady=(0, 8))
            for item_name, enemies in counters:
                internal = next((key for key, value in self.db.items.items()
                                 if value.get("dname") == item_name), None)
                tile = ctk.CTkFrame(row, fg_color=BG, corner_radius=9)
                tile.pack(side="left", padx=4, pady=3)
                icon = self.load_game_icon("item", "item_" + internal if internal else "", (58, 44))
                if icon:
                    ctk.CTkLabel(tile, text="", image=icon).pack(padx=5, pady=(5, 1))
                ctk.CTkLabel(tile, text=item_name, text_color=TEXT,
                             font=("Segoe UI", 9, "bold"), wraplength=82).pack(padx=5, pady=1)
                ctk.CTkLabel(tile, text="vs " + ", ".join(enemies),
                             text_color=MUTED, font=("Segoe UI", 8),
                             wraplength=100).pack(padx=5, pady=(0, 5))

        self.set_text(
            self.build_output,
            "Источник: OpenDota. Популярные варианты, а не обязательная последовательность покупки."
        )

    # ------------------------------------
    # SETTINGS
    # ------------------------------------

    def create_settings_tab(self):

        ctk.CTkLabel(
            self.settings,
            text="НАСТРОЙКИ DOTA2HELPER",
            font=("Segoe UI", 22, "bold")
        ).pack(
            anchor="w",
            padx=20,
            pady=20
        )

        self.topmost_switch = ctk.CTkSwitch(
            self.settings,
            text="Поверх всех окон",
            command=self.toggle_topmost
        )

        self.topmost_switch.pack(
            anchor="w",
            padx=20,
            pady=15
        )

        ctk.CTkLabel(
            self.settings,
            text="Прозрачность окна",
            font=("Segoe UI", 15)
        ).pack(
            anchor="w",
            padx=20,
            pady=10
        )

        self.opacity_slider = ctk.CTkSlider(
            self.settings,
            from_=0.4,
            to=1.0,
            width=300,
            command=self.set_opacity
        )

        self.opacity_slider.set(1.0)

        self.opacity_slider.pack(
            anchor="w",
            padx=20,
            pady=10
        )

        ctk.CTkButton(
            self.settings,
            text="Создать конфигурацию GSI",
            command=self.generate_config
        ).pack(
            anchor="w",
            padx=20,
            pady=20
        )

        ctk.CTkLabel(
            self.settings,
            text=(
                "Dota2Helper v1.0\n\n"
                "GSI Server: 127.0.0.1:8765\n"
                "Источник статистики: OpenDota\n"
                "Интервал обновления интерфейса: 250 мс\n\n"
                "Программа получает только доступные "
                "игре локальные данные GSI."
            ),
            text_color=MUTED,
            justify="left",
            font=("Segoe UI", 14)
        ).pack(
            anchor="w",
            padx=20,
            pady=20
        )

    def toggle_topmost(self):

        self.attributes(
            "-topmost",
            bool(self.topmost_switch.get())
        )

    def set_opacity(self, value):

        self.attributes(
            "-alpha",
            float(value)
        )

    def generate_config(self):

        path = create_config()

        messagebox.showinfo(
            "GSI",
            f"Конфигурация создана:\n\n{path}"
        )

    # ------------------------------------
    # UTILS
    # ------------------------------------

    @staticmethod
    def set_text(widget, text):

        widget.configure(state="normal")

        widget.delete("1.0", "end")

        widget.insert("1.0", text)

        widget.configure(state="disabled")


if __name__ == "__main__":

    app = Dota2Helper()

    app.mainloop()
