import random
from pathlib import Path

from vocabulary import Vocabulary


DATA_FILE = Path(__file__).with_name("words.json")


def show_words(vocabulary):
    if not vocabulary.cards:
        print("Словарь пуст.")
        return
    for index, card in enumerate(vocabulary.cards, start=1):
        print(f"{index}. {card.word} — {card.translation}")


def train(vocabulary):
    if not vocabulary.cards:
        print("Сначала добавьте слова в словарь.")
        return
    cards = vocabulary.cards.copy()
    random.shuffle(cards)
    correct = 0
    print("Переведите слова на русский. Для отмены введите /выход.")
    for card in cards:
        answer = input(f"{card.word}: ")
        if answer.strip().lower() == "/выход":
            print("Тренировка отменена.")
            return
        if card.check(answer):
            correct += 1
            print("Верно!")
        else:
            print("Правильный перевод:", card.translation)
    vocabulary.add_result(correct, len(cards))
    vocabulary.save()
    percent = correct / len(cards) * 100
    print(f"Результат: {correct} из {len(cards)} ({percent:.0f}%).")


def show_history(vocabulary):
    if not vocabulary.history:
        print("Завершённых тренировок пока нет.")
        return
    for result in vocabulary.history:
        print(f"{result['date']}: {result['correct']} из {result['total']}")
    total = sum(result["total"] for result in vocabulary.history)
    correct = sum(result["correct"] for result in vocabulary.history)
    print(f"Всего правильных ответов: {correct} из {total} ({correct / total * 100:.0f}%).")


def main():
    vocabulary = Vocabulary(DATA_FILE)
    try:
        vocabulary.load()
        vocabulary.save()
    except (OSError, ValueError) as error:
        print("Не удалось открыть словарь:", error)
        return
    print("Тренажёр английских слов")
    try:
        while True:
            print("\n1. Показать слова")
            print("2. Добавить слово или изменить перевод")
            print("3. Удалить слово")
            print("4. Начать тренировку")
            print("5. Показать результаты")
            print("0. Выход")
            choice = input("Выберите действие: ").strip()
            try:
                if choice == "1":
                    show_words(vocabulary)
                elif choice == "2":
                    word = input("Английское слово: ")
                    translation = input("Перевод: ")
                    added = vocabulary.add(word, translation)
                    vocabulary.save()
                    print("Слово добавлено." if added else "Перевод обновлён.")
                elif choice == "3":
                    word = input("Какое слово удалить: ")
                    if vocabulary.remove(word):
                        vocabulary.save()
                        print("Слово удалено.")
                    else:
                        print("Такого слова нет в словаре.")
                elif choice == "4":
                    train(vocabulary)
                elif choice == "5":
                    show_history(vocabulary)
                elif choice == "0":
                    print("До свидания!")
                    break
                else:
                    print("Выберите пункт из меню.")
            except (OSError, ValueError) as error:
                print("Не удалось выполнить действие:", error)
    except (EOFError, KeyboardInterrupt):
        print("\nРабота завершена.")


if __name__ == "__main__":
    main()
