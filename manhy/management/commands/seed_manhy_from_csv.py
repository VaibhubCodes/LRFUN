import csv
from pathlib import Path
from django.core.management.base import BaseCommand
from django.db import transaction
from manhy.models import Question


class Command(BaseCommand):
    help = "Seed MANHY questions from CSV files (male_questions.csv, female_questions.csv)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--male",
            type=str,
            default="manhy/seed_data/male_questions.csv",
            help="Path to male CSV file",
        )
        parser.add_argument(
            "--female",
            type=str,
            default="manhy/seed_data/female_questions.csv",
            help="Path to female CSV file",
        )
        parser.add_argument(
            "--encoding",
            type=str,
            default="utf-8",
            help="CSV encoding (default utf-8)",
        )
        parser.add_argument(
            "--delimiter",
            type=str,
            default=",",
            help="CSV delimiter (default ,)",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Validate + print counts, do not write to DB",
        )
        parser.add_argument(
            "--deactivate-missing",
            action="store_true",
            help="Deactivate questions not present in CSVs (safe sync mode)",
        )

    def handle(self, *args, **opts):
        male_path = Path(opts["male"]).resolve()
        female_path = Path(opts["female"]).resolve()
        encoding = opts["encoding"]
        delimiter = opts["delimiter"]
        dry_run = bool(opts["dry_run"])
        deactivate_missing = bool(opts["deactivate_missing"])

        if not male_path.exists():
            self.stdout.write(self.style.ERROR(f"Male CSV not found: {male_path}"))
            return
        if not female_path.exists():
            self.stdout.write(self.style.ERROR(f"Female CSV not found: {female_path}"))
            return

        male_questions = self._read_questions(male_path, encoding=encoding, delimiter=delimiter)
        female_questions = self._read_questions(female_path, encoding=encoding, delimiter=delimiter)

        if not male_questions and not female_questions:
            self.stdout.write(self.style.WARNING("No questions found in CSVs. Nothing to seed."))
            return

        self.stdout.write(self.style.NOTICE(f"Male CSV:   {male_path} -> {len(male_questions)} questions"))
        self.stdout.write(self.style.NOTICE(f"Female CSV: {female_path} -> {len(female_questions)} questions"))

        if dry_run:
            self.stdout.write(self.style.SUCCESS("Dry run completed. No DB changes made."))
            return

        with transaction.atomic():
            m_created, m_updated = self._upsert_bulk(male_questions, "M")
            f_created, f_updated = self._upsert_bulk(female_questions, "F")

            if deactivate_missing:
                self._deactivate_missing(male_questions, female_questions)

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded MANHY from CSV ✅ | Male: +{m_created} (updated {m_updated}) | "
                f"Female: +{f_created} (updated {f_updated})"
            )
        )

    def _read_questions(self, path: Path, encoding="utf-8", delimiter=","):
        """
        Accepts CSV with either:
          - a header column named 'question'
          - OR a single-column CSV without header
        Ignores blank lines.
        Deduplicates (case/space normalized).
        """
        out = []
        seen = set()

        with path.open("r", encoding=encoding, newline="") as f:
            sample = f.read(4096)
            f.seek(0)

            # If delimiter looks wrong, CSV still works but may treat full line as one field.
            reader = csv.reader(f, delimiter=delimiter)

            # Peek first row to detect header
            first_row = next(reader, None)
            if first_row is None:
                return []

            # Rebuild iterator including first row
            rows = [first_row] + list(reader)

            # Header detection
            header = [c.strip().lower() for c in first_row if c is not None]
            has_question_header = any(h == "question" for h in header)

            if has_question_header:
                # dict reader: rebuild with DictReader from start
                f.seek(0)
                dict_reader = csv.DictReader(f, delimiter=delimiter)
                for r in dict_reader:
                    text = (r.get("question") or "").strip()
                    if not text:
                        continue
                    key = " ".join(text.lower().split())
                    if key in seen:
                        continue
                    seen.add(key)
                    out.append(text)
            else:
                # single-column (or take first column)
                for r in rows:
                    if not r:
                        continue
                    text = (r[0] or "").strip()
                    if not text:
                        continue
                    key = " ".join(text.lower().split())
                    if key in seen:
                        continue
                    seen.add(key)
                    out.append(text)

        return out

    def _upsert_bulk(self, questions, gender):
        created = 0
        updated = 0

        for text in questions:
            obj, was_created = Question.objects.get_or_create(
                text=text,
                for_gender=gender,
                defaults={"is_active": True},
            )
            if was_created:
                created += 1
            else:
                # if existing but inactive, reactivate
                if not obj.is_active:
                    obj.is_active = True
                    obj.save(update_fields=["is_active"])
                    updated += 1

        return created, updated

    def _deactivate_missing(self, male_questions, female_questions):
        male_set = set(male_questions)
        female_set = set(female_questions)

        # deactivate male missing
        qs_m = Question.objects.filter(for_gender="M", is_active=True).exclude(text__in=male_set)
        qs_f = Question.objects.filter(for_gender="F", is_active=True).exclude(text__in=female_set)

        m_count = qs_m.update(is_active=False)
        f_count = qs_f.update(is_active=False)

        self.stdout.write(self.style.WARNING(f"Deactivated missing (sync mode): Male={m_count}, Female={f_count}"))