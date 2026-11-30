# Задание *4. Создание модуля text_utils
# Введите код модуля ниже
def normalize(text):
    return text.lower().strip()

def count_words(text):
    return len(text.split())

def is_palindrome(s):
    s = s.lower()
    return s == s[::-1]
