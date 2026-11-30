import json
from datetime import datetime
from pathlib import Path


class Flashcard:
    def __init__(self, word, translation):
        self.word = word.strip().lower()
        self.translation = translation.strip()
        if not self.word or not self.translation:
            raise ValueError("Слово и перевод не должны быть пустыми")

    def check(self, answer):
        return answer.strip().lower() == self.translation.lower()


class Vocabulary:
    def __init__(self, path):
        self.path = Path(path)
        self.cards = []
        self.history = []

    def load(self):
        if not self.path.exists():
            self.cards = [
                Flashcard("cat", "кот"),
                Flashcard("dog", "собака"),
                Flashcard("book", "книга"),
                Flashcard("apple", "яблоко"),
                Flashcard("house", "дом"),
            ]
            self.history = []
            return
        with open(self.path, encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            raise ValueError("Некорректный формат словаря")
        words = data.get("words")
        history = data.get("history", [])
        if not isinstance(words, list) or not isinstance(history, list):
            raise ValueError("Некорректный формат словаря")
        cards = []
        known_words = set()
        for item in words:
            if not isinstance(item, dict):
                raise ValueError("Некорректная карточка")
            word = item.get("word")
            translation = item.get("translation")
            if not isinstance(word, str) or not isinstance(translation, str):
                raise ValueError("Слово и перевод должны быть строками")
            card = Flashcard(word, translation)
            if card.word in known_words:
                raise ValueError("В словаре есть повторяющиеся слова")
            known_words.add(card.word)
            cards.append(card)
        for result in history:
            if not isinstance(result, dict):
                raise ValueError("Некорректная история тренировок")
            correct = result.get("correct")
            total = result.get("total")
            if type(correct) is not int or type(total) is not int:
                raise ValueError("Некорректный результат тренировки")
            if total <= 0 or not 0 <= correct <= total or not isinstance(result.get("date"), str):
                raise ValueError("Некорректный результат тренировки")
        self.cards = cards
        self.history = history

    def save(self):
        data = {
            "words": [
                {"word": card.word, "translation": card.translation}
                for card in self.cards
            ],
            "history": self.history,
        }
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def add(self, word, translation):
        new_card = Flashcard(word, translation)
        for card in self.cards:
            if card.word == new_card.word:
                card.translation = new_card.translation
                return False
        self.cards.append(new_card)
        return True

    def remove(self, word):
        word = word.strip().lower()
        for index, card in enumerate(self.cards):
            if card.word == word:
                del self.cards[index]
                return True
        return False

    def add_result(self, correct, total):
        if type(correct) is not int or type(total) is not int or total <= 0 or not 0 <= correct <= total:
            raise ValueError("Некорректный результат тренировки")
        self.history.append({
            "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "correct": correct,
            "total": total,
        })
