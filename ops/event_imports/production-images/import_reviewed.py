"""Explicitly reviewed, image-complete catalog import; explicit Radar production or TEST target."""

import argparse
import copy
import hashlib
import json
import os
import sys
from pathlib import Path
from urllib.parse import urlsplit


def guard_target(database, target="production"):
    expected = {
        "production": "radar_community_prod",
        "test": "radar_community_test",
    }.get(target)
    if (
        database.get("ENGINE") != "django.db.backends.postgresql"
        or not expected
        or database.get("NAME") != expected
        or database.get("HOST") not in ("127.0.0.1", "localhost")
        or str(database.get("PORT")) != "55433"
    ):
        raise ValueError(
            "Only the explicitly selected Radar PostgreSQL instance is authorized"
        )


def read_batch(path, checksum):
    raw = Path(path).read_bytes()
    if len(raw) > 2 * 1024 * 1024 or hashlib.sha256(raw).hexdigest() != checksum:
        raise ValueError("Reviewed batch bytes differ")
    data = json.loads(raw)
    rows = data.get("events", [])
    if (
        data.get("version") != 1
        or data.get("target") != "radarcultural.mx"
        or len(rows) != 50
    ):
        raise ValueError("Exactly fifty reviewed production entries are required")
    identifiers = [row["node"]["@id"] for row in rows]
    if len(set(identifiers)) != 50:
        raise ValueError("Duplicate external identity in batch")
    for row in rows:
        if row["image_license"] not in ("CC0-1.0", "CC-BY-4.0", "CC-BY-SA-4.0"):
            raise ValueError("Image rights are not representable")
        if not row["image_credit"] or not row["image_evidence"]:
            raise ValueError("Image attribution/evidence missing")
        if (
            urlsplit(row["node"]["url"]).hostname
            != urlsplit(data["sources"][row["source"]]["base_url"]).hostname
        ):
            raise ValueError("Event/source origin mismatch")
    return data


def import_reviewed(data, checksum, actor_name, *, apply=False, target="production"):
    from apps.harvesting.services import (
        authorize,
    )
    from django.conf import settings
    from django.contrib.auth import get_user_model
    from django.db import connection

    guard_target(connection.settings_dict, target)
    origin = {
        "production": "https://radarcultural.mx",
        "test": "https://test.radarcultural.mx",
    }[target]
    if settings.DEBUG or settings.FRONTEND_ORIGIN.rstrip("/") != origin:
        raise ValueError("The live production origin and DEBUG=False are required")
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_database(), inet_server_port()")
        if cursor.fetchone() != (connection.settings_dict["NAME"], 55433):
            raise ValueError("Connected database identity mismatch")
    actor = authorize(
        get_user_model().objects.get(username=actor_name), "harvesting.configure_source"
    )
    return _apply_reviewed_rows(data, checksum, actor, apply=apply)


def _apply_reviewed_rows(data, checksum, actor, *, apply):
    from apps.catalog.models import Category
    from apps.events.models import Event, lock_event_writes
    from apps.events.services.image_cache import cache_path, key_for
    from apps.harvesting.documents import document_items
    from apps.harvesting.models import Record, Revision, Source
    from apps.harvesting.services import (
        _normalize_items,
        _persist,
        configure_source,
        review,
    )
    from django.conf import settings
    from django.db import transaction
    from django.test.utils import override_settings

    for row in data["events"]:
        url = row["node"]["image"]["contentUrl"]
        if key_for(url) != row["image_asset"]["key"]:
            raise ValueError("Image key mismatch")
        image = cache_path(url)
        if (
            not image.is_file()
            or hashlib.sha256(image.read_bytes()).hexdigest()
            != row["image_asset"]["sha256"]
        ):
            raise ValueError("Reviewed WebP is absent or differs")
    before_ids = set(Event.objects.values_list("id", flat=True))
    created = unchanged = 0
    accepted_ids = []
    with override_settings(HARVESTING_ENABLED=True), transaction.atomic():
        lock_event_writes()
        sources = {}
        for key, specification in data["sources"].items():
            existing = Source.objects.filter(slug=specification["slug"]).first()
            if existing:
                if (
                    existing.base_url.rstrip("/")
                    != specification["base_url"].rstrip("/")
                    or not existing.is_active
                ):
                    raise ValueError(
                        "Existing source differs; no silent reconfiguration"
                    )
                sources[key] = existing
            else:
                rights = copy.deepcopy(specification["rights"])
                rights["image"].pop("credit", None)
                sources[key] = configure_source(
                    actor=actor,
                    slug=specification["slug"],
                    name=specification["name"],
                    base_url=specification["base_url"],
                    time_zone=specification["time_zone"],
                    formats=["jsonld"],
                    rights=rights,
                    authorization=specification["authorization"],
                    apply=True,
                )
        for row in data["events"]:
            source = sources[row["source"]]
            # Explicit per-image rights in this operator-reviewed adapter; never alter
            # the source configuration/version to change credits between rows.
            per_item = copy.copy(source)
            per_item.rights = copy.deepcopy(source.rights)
            per_item.rights["image"] = {
                "id": row["image_license"],
                "evidence": row["image_evidence"],
                "credit": row["image_credit"],
            }
            content = json.dumps(row["node"], ensure_ascii=False)
            items = document_items(content, "jsonld", per_item)
            normalized = _normalize_items(items, per_item, actor, "jsonld")
            if (
                len(normalized) != 1
                or normalized[0]["errors"]
                or not normalized[0]["payload"]["event"].get(
                    "include_image_in_open_data"
                )
            ):
                raise ValueError(
                    "A reviewed row failed normalization: " + str(normalized)
                )
            known = Record.objects.filter(source=source, event__isnull=False).values(
                "event_id"
            )
            if (
                Event.objects.filter(source_url=row["node"]["url"])
                .exclude(pk__in=known)
                .exists()
            ):
                raise ValueError(
                    "Canonical source already exists outside its reviewed record"
                )
            result = _persist(
                actor=actor,
                source=source,
                format="jsonld",
                normalized=normalized,
                file_sha256=checksum,
                apply=True,
            )
            if result["quarantined"]:
                raise ValueError("A quarantined row must never publish")
            created += result["created"]
            unchanged += result["unchanged"]
            for entry in result["revisions"]:
                proposal = Revision.objects.get(pk=entry["id"])
                review(
                    actor=actor,
                    revision_id=proposal.pk,
                    accept=True,
                    reason=(
                        "Owner-authorized selection; original facts, dates, image rights, "
                        "attribution and prepared WebP checked."
                    ),
                )
            record = Record.objects.get(
                source=source, external_id=normalized[0]["external_id"]
            )
            event = Event.objects.get(pk=record.event_id)
            if result["created"]:
                category, _ = Category.objects.get_or_create(name=row["category"])
                event.categories.add(category)
                event.links = [
                    {"label": "Anuncio original", "url": row["official_url"]},
                    {
                        "label": "Evidencia y derechos de la imagen",
                        "url": row["image_evidence"],
                    },
                ]
                event.full_clean()
                event.save(update_fields=["links", "updated_at"])
            if not event.image_url.startswith(
                settings.FRONTEND_ORIGIN.rstrip("/") + "/backend/media/events/"
            ):
                raise ValueError(
                    "Prepared local image was not applied: "
                    + event.title
                    + " / "
                    + event.image_url
                )
            if not Event.objects.public().filter(pk=event.pk).exists():
                raise ValueError("An accepted event is absent from the public catalog")
            accepted_ids.append(str(event.pk))
        if len(set(accepted_ids)) != 50:
            raise ValueError("Import does not identify fifty distinct public events")
        if not before_ids.issubset(set(Event.objects.values_list("id", flat=True))):
            raise ValueError("Existing events disappeared")
        if not apply:
            transaction.set_rollback(True)
    return {
        "applied": apply,
        "target": settings.FRONTEND_ORIGIN,
        "created_revisions": created,
        "unchanged": unchanged,
        "reviewed_public_events": len(accepted_ids),
        "existing_event_ids_preserved": True,
        "event_ids": accepted_ids,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch", type=Path)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--actor", required=True)
    parser.add_argument("--backend", required=True)
    parser.add_argument(
        "--target", choices=["production", "test"], default="production"
    )
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    if args.report.exists():
        parser.error(
            "Choose a new private report path; existing reports are preserved."
        )
    data = read_batch(args.batch, args.sha256)
    sys.path.insert(0, args.backend)
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "radar_api.settings")
    import django

    django.setup()
    result = import_reviewed(
        data, args.sha256, args.actor, apply=args.apply, target=args.target
    )
    with args.report.open("x") as output:
        json.dump(result, output, indent=2)
    args.report.chmod(0o600)
    print(
        json.dumps({key: value for key, value in result.items() if key != "event_ids"})
    )


if __name__ == "__main__":
    main()
