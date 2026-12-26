"""Середовище тестів: окрема база, яку не поділяють із запущеним застосунком."""

import os

# Задаємо до першого імпорту app, бо налаштування читаються один раз.
os.environ["DB_NAME"] = os.environ.get("DB_NAME", "airq") + "_test"
os.environ["BCRYPT_ROUNDS"] = "4"
