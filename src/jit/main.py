from dataclasses import dataclass

from pydantic import ValidationError

from jit.connectors.hh_api_employer import HHApiEmployerConnector
from jit.core.filtering import get_active_role_keywords, is_target_internship
from jit.core.models import NormalizedVacancy
from jit.exports.csv_excel import build_export_basename, export_to_csv, export_to_excel
from jit.logging_config import setup_logging
from jit.notifications.telegram import send_new_vacancies
from jit.settings import get_settings
from jit.storage.sqlite import (
    connect,
    count_vacancies,
    init_db,
    insert_vacancy,
    list_vacancies,
    list_vacancies_for_export,
)


@dataclass
class ConnectorRunMetrics:
    name: str
    fetched: int = 0
    parsed: int = 0
    parse_errors: int = 0
    filtered: int = 0
    validation_errors: int = 0
    insert_attempts: int = 0
    new_inserts: int = 0
    fetch_errors: int = 0
    fetched_label: str = "fetched=0"


def _safe_validate(vacancy: NormalizedVacancy) -> NormalizedVacancy | None:
    try:
        # Validation is already done inside connectors; second pass is a safety net.
        return NormalizedVacancy.model_validate(vacancy.model_dump())
    except ValidationError as exc:
        print(f"normalize_error={exc}")
        return None


def main() -> None:
    setup_logging()
    settings = get_settings()

    conn = connect(settings.sqlite_path)
    init_db(conn)

    connectors: list[tuple[str, HHApiEmployerConnector]] = []
    for entry in settings.hh_bigtech_employers:
        if ":" not in entry:
            print(f"config_warning=invalid_HH_BIGTECH_EMPLOYERS_entry:{entry}")
            continue
        alias, employer_id = entry.split(":", 1)
        alias = alias.strip().lower()
        employer_id = employer_id.strip()
        if not alias or not employer_id:
            print(f"config_warning=invalid_HH_BIGTECH_EMPLOYERS_entry:{entry}")
            continue

        connector_name = f"hh_api_{alias}"
        connectors.append(
            (
                connector_name,
                HHApiEmployerConnector(
                    source_name=connector_name,
                    base_url=settings.hh_api_base_url,
                    employer_id=employer_id,
                    per_page=settings.hh_per_page,
                    max_pages=settings.hh_max_pages,
                    search_text=settings.hh_search_text,
                    timeout_sec=settings.http_timeout_sec,
                    retry_attempts=settings.retry_attempts,
                    retry_initial_delay_sec=settings.retry_initial_delay_sec,
                    retry_backoff_factor=settings.retry_backoff_factor,
                ),
            )
        )

    newly_inserted: list[NormalizedVacancy] = []
    metrics_by_connector: list[ConnectorRunMetrics] = []

    print(f"hello pipeline | env={settings.app_env} | db={settings.sqlite_path}")
    print(
        "filters | mode={mode} | internship={internship} | roles={roles}".format(
            mode=settings.filter_mode,
            internship=", ".join(settings.internship_keywords),
            roles=", ".join(get_active_role_keywords()),
        )
    )
    print(
        "network | timeout={timeout}s | retries={retries} | backoff={backoff}x".format(
            timeout=settings.http_timeout_sec,
            retries=settings.retry_attempts,
            backoff=settings.retry_backoff_factor,
        )
    )
    print(f"sources | hh_bigtech_employers={', '.join(settings.hh_bigtech_employers)}")

    for connector_name, connector in connectors:
        metrics = ConnectorRunMetrics(name=connector_name)
        try:
            raw_payload = connector.fetch()
        except Exception as exc:
            metrics.fetch_errors += 1
            metrics_by_connector.append(metrics)
            print(f"connector={connector_name} | fetch_error={exc}")
            continue

        parsed, parse_errors = connector.parse(raw_payload)
        filtered = [vacancy for vacancy in parsed if is_target_internship(vacancy.title)]
        metrics.parsed = len(parsed)
        metrics.parse_errors = parse_errors
        metrics.filtered = len(filtered)

        for vacancy in filtered:
            valid_vacancy = _safe_validate(vacancy)
            if valid_vacancy is None:
                metrics.validation_errors += 1
                continue

            was_inserted = insert_vacancy(conn, valid_vacancy)
            metrics.insert_attempts += 1
            if was_inserted:
                metrics.new_inserts += 1
                newly_inserted.append(valid_vacancy)

        fetched_count = len(raw_payload) if isinstance(raw_payload, list) else len(str(raw_payload))
        if isinstance(raw_payload, str):
            metrics.fetched_label = f"html_len={fetched_count}"
        else:
            metrics.fetched_label = f"fetched={fetched_count}"
        metrics.fetched = fetched_count
        metrics_by_connector.append(metrics)

        print(
            "connector={name} | {fetched_label} | parsed={parsed} | parse_errors={parse_errors} | "
            "filtered={filtered} | validation_errors={validation_errors} | insert_attempts={attempts} | "
            "new_inserts={new}".format(
                name=metrics.name,
                fetched_label=metrics.fetched_label,
                parsed=metrics.parsed,
                parse_errors=metrics.parse_errors,
                filtered=metrics.filtered,
                validation_errors=metrics.validation_errors,
                attempts=metrics.insert_attempts,
                new=metrics.new_inserts,
            )
        )

    total = count_vacancies(conn)
    total_insert_attempts = sum(item.insert_attempts for item in metrics_by_connector)
    total_new_inserts = sum(item.new_inserts for item in metrics_by_connector)
    total_fetch_errors = sum(item.fetch_errors for item in metrics_by_connector)
    total_parse_errors = sum(item.parse_errors for item in metrics_by_connector)
    total_validation_errors = sum(item.validation_errors for item in metrics_by_connector)
    last_rows = list_vacancies(conn, limit=5)
    print(
        "pipeline_summary | connectors={connectors} | insert_attempts={attempts} | new_inserts={new} | "
        "fetch_errors={fetch_errors} | parse_errors={parse_errors} | validation_errors={validation_errors} | "
        "total_in_db={total_db}".format(
            connectors=len(metrics_by_connector),
            attempts=total_insert_attempts,
            new=total_new_inserts,
            fetch_errors=total_fetch_errors,
            parse_errors=total_parse_errors,
            validation_errors=total_validation_errors,
            total_db=total,
        )
    )

    if newly_inserted:
        notify_batch = newly_inserted[: settings.max_telegram_notifications]
        try:
            sent = send_new_vacancies(
                vacancies=notify_batch,
                bot_token=settings.telegram_bot_token,
                chat_id=settings.telegram_chat_id,
            )
            if sent:
                print(f"telegram_sent={sent}")
                if len(newly_inserted) > sent:
                    print(f"telegram_skipped_due_to_limit={len(newly_inserted) - sent}")
            else:
                print("telegram_skipped=missing_token_or_chat_id")
        except Exception as exc:
            print(f"telegram_error={exc}")
    else:
        print("telegram_skipped=no_new_vacancies")

    for row in last_rows:
        print(
            f"- [{row['source']}] {row['title']} | {row['company']} | "
            f"external_id={row['external_id']} | first_seen_at={row['first_seen_at']}"
        )

    export_rows = [dict(row) for row in list_vacancies_for_export(conn)]
    export_base = build_export_basename(prefix="vacancies")
    csv_path = export_to_csv(export_rows, f"{settings.exports_dir}/{export_base}.csv")
    xlsx_path = export_to_excel(export_rows, f"{settings.exports_dir}/{export_base}.xlsx")
    print(f"exports_done | rows={len(export_rows)} | csv={csv_path} | xlsx={xlsx_path}")

    conn.close()


if __name__ == "__main__":
    main()
