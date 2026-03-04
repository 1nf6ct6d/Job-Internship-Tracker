from typing import Iterable

import requests

from jit.core.models import NormalizedVacancy


def format_vacancy_message(vacancy: NormalizedVacancy) -> str:
    return (
        "Оповещение: новая вакансия\n"
        f"Компания: {vacancy.company}\n"
        f"Ссылка: {vacancy.url}"
    )


def send_new_vacancies(
    *,
    vacancies: Iterable[NormalizedVacancy],
    bot_token: str,
    chat_id: str,
    timeout_sec: int = 15,
) -> int:
    if not bot_token or not chat_id:
        return 0

    api_url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    sent = 0
    for vacancy in vacancies:
        message = format_vacancy_message(vacancy)
        response = requests.post(
            api_url,
            json={"chat_id": chat_id, "text": message, "disable_web_page_preview": True},
            timeout=timeout_sec,
        )
        response.raise_for_status()
        sent += 1
    return sent
