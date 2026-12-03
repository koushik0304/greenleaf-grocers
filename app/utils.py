"""Input validation, CSV helpers and access control."""
import csv
import io
import math
from datetime import date, datetime
from functools import wraps

from flask import Response, abort, redirect, session, url_for


class ValidationError(ValueError):
    pass


def parse_int(value, field, minimum=0):
    try:
        number = int(str(value).strip())
    except ValueError:
        raise ValidationError(f"{field} must be a whole number.")
    if number < minimum or number > 1_000_000:
        raise ValidationError(f"{field} must be between {minimum} and 1000000.")
    return number


def parse_float(value, field, minimum=0.0, maximum=1_000_000.0):
    try:
        number = float(str(value).strip())
    except ValueError:
        raise ValidationError(f"{field} must be a number.")
    if not math.isfinite(number) or not minimum <= number <= maximum:
        raise ValidationError(f"{field} must be between {minimum:g} and {maximum:g}.")
    return number


def parse_date(value, field="Date", required=False):
    value = (value or "").strip()
    if not value:
        if required:
            raise ValidationError(f"{field} is required.")
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d").date().isoformat()
    except ValueError:
        raise ValidationError(f"{field} must be a valid date (YYYY-MM-DD).")


def date_range(args, default_start, default_end=None):
    start = parse_date(args.get("start")) or default_start.isoformat()
    end = parse_date(args.get("end")) or (default_end or date.today()).isoformat()
    if start > end:
        raise ValidationError("Start date must not be after end date.")
    return start, end


def _safe_cell(value):
    # Stop spreadsheet programs from running text cells as formulas.
    if isinstance(value, str) and value.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + value
    return value


def csv_response(filename, header, rows):
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(header)
    writer.writerows([[_safe_cell(v) for v in row] for row in rows])
    return Response(buffer.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment; filename={filename}"})


def role_required(*roles):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if "user_id" not in session:
                return redirect(url_for("main.login"))
            if roles and session.get("role") not in roles:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator
