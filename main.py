"""Мобильный фитнес-дневник. Python + Kivy + SQLite."""
import os
import sqlite3
from datetime import date, timedelta

from kivy.app import App
from kivy.core.window import Window
from kivy.lang import Builder
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.utils import platform

KV = """
<Field@TextInput>:
    multiline: False
    write_tab: False
    size_hint_y: None
    height: dp(44)

<Btn@Button>:
    size_hint_y: None
    height: dp(48)

TabbedPanel:
    do_default_tab: False
    tab_width: self.width / 3 - dp(2)

    TabbedPanelItem:
        text: "Добавить"
        BoxLayout:
            orientation: "vertical"
            padding: dp(16)
            spacing: dp(8)
            Field:
                id: name
                hint_text: "Упражнение (например, приседания)"
            Field:
                id: sets
                hint_text: "Подходы"
                input_filter: "int"
            Field:
                id: reps
                hint_text: "Повторения"
                input_filter: "int"
            Field:
                id: weight
                hint_text: "Вес, кг"
                input_filter: "float"
            Field:
                id: minutes
                hint_text: "Длительность, мин"
                input_filter: "int"
            Btn:
                text: "Сохранить"
                on_release: app.save()
            Label:
                id: message
            Widget:

    TabbedPanelItem:
        text: "История"
        on_release: app.show_history()
        ScrollView:
            BoxLayout:
                id: history
                orientation: "vertical"
                size_hint_y: None
                height: self.minimum_height
                padding: dp(8)
                spacing: dp(8)

    TabbedPanelItem:
        text: "Статистика"
        on_release: app.show_stats()
        Label:
            id: stats
            text_size: self.width - dp(32), None
            halign: "center"
"""


class FitnessApp(App):
    title = "Фитнес-дневник"

    def build(self):
        if platform not in ("android", "ios"):
            Window.size = (380, 680)  # на компьютере имитируем телефон
        os.makedirs(self.user_data_dir, exist_ok=True)
        self.db = sqlite3.connect(os.path.join(self.user_data_dir, "diary.db"))
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS workouts ("
            "id INTEGER PRIMARY KEY, day TEXT, name TEXT, sets INTEGER, "
            "reps INTEGER, weight REAL, minutes INTEGER)"
        )
        return Builder.load_string(KV)

    def save(self):
        ids = self.root.ids
        name = ids["name"].text.strip()
        if not name:
            ids.message.text = "Введите название упражнения"
            return
        try:
            sets = int(ids.sets.text or 0)
            reps = int(ids.reps.text or 0)
            weight = float(ids.weight.text or 0)
            minutes = int(ids.minutes.text or 0)
        except ValueError:
            ids.message.text = "Проверьте числа"
            return
        if min(sets, reps, weight, minutes) < 0:
            ids.message.text = "Числа не могут быть отрицательными"
            return
        with self.db:
            self.db.execute(
                "INSERT INTO workouts (day, name, sets, reps, weight, minutes) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (date.today().isoformat(), name, sets, reps, weight, minutes),
            )
        for key in ("name", "sets", "reps", "weight", "minutes"):
            ids[key].text = ""
        ids.message.text = "Тренировка сохранена"

    def show_history(self):
        box = self.root.ids.history
        box.clear_widgets()
        rows = self.db.execute(
            "SELECT id, day, name, sets, reps, weight, minutes "
            "FROM workouts ORDER BY id DESC"
        ).fetchall()
        if not rows:
            box.add_widget(Label(text="Пока нет записей", size_hint_y=None, height=dp(60)))
        for row_id, day, name, sets, reps, weight, minutes in rows:
            row = BoxLayout(size_hint_y=None, height=dp(70), spacing=dp(8))
            info = Label(
                text=f"{day}  {name}\n{sets} x {reps}, {weight:g} кг, {minutes} мин",
                halign="left", valign="middle",
            )
            info.bind(size=lambda widget, size: setattr(widget, "text_size", size))
            button = Button(text="Удалить", size_hint_x=None, width=dp(90))
            button.bind(on_release=lambda _, i=row_id: self.delete(i))
            row.add_widget(info)
            row.add_widget(button)
            box.add_widget(row)

    def delete(self, row_id):
        with self.db:
            self.db.execute("DELETE FROM workouts WHERE id = ?", (row_id,))
        self.show_history()

    def show_stats(self):
        week_ago = (date.today() - timedelta(days=6)).isoformat()
        query = (
            "SELECT COUNT(DISTINCT day), COUNT(*), COALESCE(SUM(minutes), 0), "
            "COALESCE(SUM(sets * reps * weight), 0) FROM workouts WHERE day >= ?"
        )
        blocks = []
        for title, start in (("За 7 дней", week_ago), ("За всё время", "")):
            days, count, minutes, volume = self.db.execute(query, (start,)).fetchone()
            blocks.append(
                f"{title}\n\nДней с тренировками: {days}\nУпражнений: {count}\n"
                f"Минут: {minutes}\nПоднятый вес: {volume:g} кг"
            )
        self.root.ids.stats.text = "\n\n\n".join(blocks)

    def on_stop(self):
        self.db.close()


if __name__ == "__main__":
    FitnessApp().run()