"""Illustrative monthly costs. No network, records or patient data."""
import os
from dataclasses import dataclass
from decimal import Decimal as D

STT_BLOCK = D("0.1626")  # mono, per started 15 seconds
TTS_REQUEST = D("0.1626")  # general, short phrase
MODES = ("SpeechKit general", "SpeechKit LiveTTS", "Realtime Max TTS Live")


@dataclass(frozen=True)
class Plan:
    attempts: int = 10000
    people_pct: int = 30
    seconds: int = 90
    machines_pct: int = 10
    attempt_kopecks: int = 80
    minute_kopecks: int = 198
    billing_step: int = 1
    fixed_rub: int = 2700
    input_tokens: int = 4000
    voice_seconds: int = 25

    def __post_init__(self):
        if any(type(n) is not int or not 0 <= n <= 10**8 for n in vars(self).values()):
            raise ValueError("Нужны целые неотрицательные значения до 100 млн.")
        if not self.attempts or not 1 <= self.seconds <= 3600:
            raise ValueError("Нужны попытки и разговор от 1 до 3600 секунд.")
        if not 1 <= self.voice_seconds <= 60:
            raise ValueError("Ожидается 1–60 секунд синтеза на минуту.")
        if self.people_pct + self.machines_pct > 100 or self.billing_step not in (1, 60):
            raise ValueError("Сумма долей до 100%, шаг связи 1 или 60 секунд.")


def estimate(p, mode=MODES[0]):
    if mode not in MODES:
        raise ValueError("Неизвестная модель")
    realtime = mode == MODES[2]
    people = D(p.attempts) * p.people_pct / 100
    machines = D(p.attempts) * p.machines_pct / 100
    minutes = people * p.seconds / 60

    def blocks(seconds, step):
        return (seconds + step - 1) // step

    def phone(seconds):
        return D(blocks(seconds, p.billing_step) * p.billing_step * p.minute_kopecks) / 6000

    # 150 output + 500 tool tokens per human minute. No paid file search.
    if realtime:
        stt = minutes * 60 * D("0.0264")
        tts = minutes * p.voice_seconds * D("0.05")
        model = p.input_tokens * D("0.2") + 150 * D("0.3") + 500 * D("0.05")
        machine_stt = 12 * D("0.0264")
    else:
        stt = people * blocks(p.seconds, 15) * STT_BLOCK
        tts = minutes * 4 * (TTS_REQUEST if mode == MODES[0] else D("0.25"))
        model = p.input_tokens * D("0.1") + 150 * D("0.2") + 500 * D("0.025")
        machine_stt = STT_BLOCK

    costs = {
        "Связь с людьми": people * phone(p.seconds),
        "Распознавание": stt,
        "Синтез": tts,
        "Языковая модель": minutes * model / 1000,
        "Автоответчики (связь и распознавание)": machines * (phone(12) + machine_stt),
        "Сборы за все попытки": D(p.attempts * p.attempt_kopecks) / 100,
        "Фиксированные расходы": D(p.fixed_rub),
    }
    total = sum(costs.values())
    return costs, minutes, total, total / minutes if minutes else None


def rub(amount):
    if amount is None:
        return "—"
    return f"{amount:,.2f}".replace(",", " ").replace(".", ",")


def report(plan):
    print("## Расходы за месяц · модель на условных данных\n")
    print("| Сценарий | Попытки | Люди | Секунд | Автоответчики | Минут с людьми | general ₽/мин | LiveTTS ₽/мин | Realtime ₽/мин |")
    print("|:---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for title, p in [
        ("Ваш расчёт", plan), ("Малый объём", Plan(attempts=1000)),
        ("Мало ответов", Plan(people_pct=10, seconds=45)),
        ("Базовый", Plan()), ("Много ответов", Plan(people_pct=50, seconds=120)),
    ]:
        minutes = estimate(p)[1]
        units = " | ".join(rub(estimate(p, mode)[3]) for mode in MODES)
        print(f"| {title} | {p.attempts} | {p.people_pct}% | {p.seconds} | "
              f"{p.machines_pct}% | {rub(minutes)} | {units} |")
    print("\nВвод меняет только первую строку и детализацию ниже. Прочерк означает отсутствие живых разговоров.")
    print(f"\nСвязь — {plan.minute_kopecks} коп/мин с шагом {plan.billing_step} с "
          f"и {plan.attempt_kopecks} коп за попытку. На минуту — {plan.input_tokens} входных токенов, "
          f"в Realtime — {plan.voice_seconds} с голоса.")
    results = [estimate(plan, mode) for mode in MODES]
    print("\n| Расходы, ₽ | " + " | ".join(MODES) + " |\n|:---|---:|---:|---:|")
    for name in results[0][0]:
        print(f"| {name} | " + " | ".join(rub(row[0][name]) for row in results) + " |")
    for label, index in [("Итого за месяц", 2), ("За минуту с человеком", 3)]:
        print(f"| **{label}** | " + " | ".join(rub(row[index]) for row in results) + " |")
    print("\nБез разовых затрат, труда и платных интеграций. Условия и источники в COSTS.md.")


if __name__ == "__main__":
    report(Plan(**{k: int(v) for k in Plan.__annotations__
                   if (v := os.getenv("DV_" + k.upper()))}))
