"""Input validation, blood-group compatibility and distance helpers."""

import math
import re
from datetime import date

BLOOD_GROUPS = ('A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-')

# For each *recipient* blood group, the donor groups that can safely give to them.
COMPATIBLE_DONORS = {
    'A+': ('A+', 'A-', 'O+', 'O-'),
    'A-': ('A-', 'O-'),
    'B+': ('B+', 'B-', 'O+', 'O-'),
    'B-': ('B-', 'O-'),
    'AB+': BLOOD_GROUPS,
    'AB-': ('A-', 'B-', 'AB-', 'O-'),
    'O+': ('O+', 'O-'),
    'O-': ('O-',),
}

EMAIL_RE = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')
PHONE_RE = re.compile(r'^\+?[0-9][0-9 \-]{6,14}$')
HOSPITAL_ID_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9\-]{2,19}$')
MONTH_RE = re.compile(r'^\d{4}-(0[1-9]|1[0-2])$')
DATE_RE = re.compile(r'^\d{4}-\d{2}-\d{2}$')

URGENCY_LEVELS = ('normal', 'urgent', 'critical')
FACILITY_TYPES = ('hospital', 'blood_bank')
MAX_UNITS = 10

# Matching rules for new blood requests.
MATCH_RADIUS_KM = 50.0
MAX_MATCHES = 25

EARTH_RADIUS_KM = 6371.0


class ValidationError(Exception):
    def __init__(self, message, field=None):
        super().__init__(message)
        self.message = message
        self.field = field


def haversine_km(lat1, lon1, lat2, lon2):
    d_lat = math.radians(lat2 - lat1)
    d_lon = math.radians(lon2 - lon1)
    a = (math.sin(d_lat / 2) ** 2
         + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(d_lon / 2) ** 2)
    return EARTH_RADIUS_KM * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def compatible_donor_groups(recipient_group):
    return COMPATIBLE_DONORS.get(recipient_group)


# ---------------------------------------------------------------- field helpers

def _text(data, key, label, *, min_len=1, max_len=100, required=True):
    value = data.get(key)
    if value is None:
        value = ''
    if not isinstance(value, str):
        raise ValidationError(f'{label} must be text.', key)
    value = value.strip()
    if not value:
        if required:
            raise ValidationError(f'{label} is required.', key)
        return None
    if len(value) < min_len:
        raise ValidationError(f'{label} must be at least {min_len} characters.', key)
    if len(value) > max_len:
        raise ValidationError(f'{label} must be at most {max_len} characters.', key)
    return value


def _email(data):
    value = _text(data, 'email', 'Email', max_len=254).lower()
    if not EMAIL_RE.match(value):
        raise ValidationError('Please enter a valid email address.', 'email')
    return value


def _password(data):
    value = data.get('password')
    if not isinstance(value, str) or not value:
        raise ValidationError('Password is required.', 'password')
    if len(value) < 8:
        raise ValidationError('Password must be at least 8 characters.', 'password')
    if len(value) > 128:
        raise ValidationError('Password must be at most 128 characters.', 'password')
    return value


def _contact(data):
    value = _text(data, 'contact', 'Contact number', max_len=20)
    if not PHONE_RE.match(value):
        raise ValidationError('Contact number must be 7–15 digits (an optional leading + is allowed).', 'contact')
    return value


def _blood_group(data, key='blood_group', label='Blood group', required=True):
    value = _text(data, key, label, max_len=3, required=required)
    if value is None:
        return None
    value = value.upper()
    if value not in BLOOD_GROUPS:
        raise ValidationError(f'{label} must be one of {", ".join(BLOOD_GROUPS)}.', key)
    return value


def _age(data):
    raw = data.get('age')
    try:
        age = int(raw)
    except (TypeError, ValueError):
        raise ValidationError('Age must be a whole number.', 'age')
    if not 18 <= age <= 65:
        raise ValidationError('Donors must be between 18 and 65 years old.', 'age')
    return age


def _coordinate(data, key, limit, label):
    raw = data.get(key)
    if raw is None or raw == '':
        raise ValidationError(f'{label} is required. Pick a location on the map.', key)
    try:
        value = float(raw)
    except (TypeError, ValueError):
        raise ValidationError(f'{label} must be a number.', key)
    if not math.isfinite(value) or abs(value) > limit:
        raise ValidationError(f'{label} is out of range.', key)
    return value


def _last_donation_month(data):
    value = _text(data, 'last_donation_month', 'Last donation month', max_len=7, required=False)
    if value is None:
        return None
    if not MONTH_RE.match(value):
        raise ValidationError('Last donation month must look like YYYY-MM.', 'last_donation_month')
    year, month = (int(part) for part in value.split('-'))
    today = date.today()
    if (year, month) > (today.year, today.month):
        raise ValidationError('Last donation month cannot be in the future.', 'last_donation_month')
    return value


# ------------------------------------------------------------ record cleaners

def clean_donor(data, *, with_password):
    cleaned = {
        'name': _text(data, 'name', 'Full name', min_len=2, max_len=100),
        'contact': _contact(data),
        'blood_group': _blood_group(data),
        'age': _age(data),
        'latitude': _coordinate(data, 'latitude', 90, 'Latitude'),
        'longitude': _coordinate(data, 'longitude', 180, 'Longitude'),
        'last_donation_month': _last_donation_month(data),
    }
    if with_password:
        cleaned['email'] = _email(data)
        cleaned['password'] = _password(data)
    return cleaned


def clean_receiver(data, *, with_password):
    cleaned = {
        'name': _text(data, 'name', 'Full name', min_len=2, max_len=100),
        'contact': _contact(data),
        'hospital_name': _text(data, 'hospital_name', 'Hospital / clinic name', min_len=2, max_len=150),
        'blood_group': _blood_group(data, label='Usual blood group', required=False),
        'latitude': _coordinate(data, 'latitude', 90, 'Latitude'),
        'longitude': _coordinate(data, 'longitude', 180, 'Longitude'),
    }
    if with_password:
        cleaned['email'] = _email(data)
        cleaned['password'] = _password(data)
    return cleaned


def clean_hospital(data, *, with_password):
    facility_type = str(data.get('facility_type') or 'hospital').strip()
    if facility_type not in FACILITY_TYPES:
        raise ValidationError('Choose Hospital or Blood bank.', 'facility_type')
    cleaned = {
        'name': _text(data, 'name', 'Hospital name', min_len=2, max_len=150),
        'contact': _contact(data),
        'address': _text(data, 'address', 'Address', min_len=5, max_len=255),
        'facility_type': facility_type,
        'latitude': _coordinate(data, 'latitude', 90, 'Latitude'),
        'longitude': _coordinate(data, 'longitude', 180, 'Longitude'),
    }
    if with_password:
        hospital_id = _text(data, 'hospital_id', 'Hospital ID', max_len=20)
        if not HOSPITAL_ID_RE.match(hospital_id):
            raise ValidationError(
                'Hospital ID must be 3–20 letters, digits or hyphens.', 'hospital_id')
        cleaned['hospital_id'] = hospital_id
        cleaned['email'] = _email(data)
        cleaned['password'] = _password(data)
    return cleaned


def clean_search_blood_group(value):
    if value in (None, '', 'all'):
        return None
    value = str(value).upper()
    if value not in BLOOD_GROUPS:
        raise ValidationError(f'Unknown blood group “{value}”.', 'blood_group')
    return value


def _date(data, key, label):
    value = _text(data, key, label, max_len=10, required=False)
    if value is None:
        return None
    if not DATE_RE.match(value):
        raise ValidationError(f'{label} must be a date (YYYY-MM-DD).', key)
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        raise ValidationError(f'{label} is not a valid date.', key)
    if parsed < date.today():
        raise ValidationError(f'{label} cannot be in the past.', key)
    return value


def clean_blood_request(data):
    units_raw = data.get('units')
    try:
        units = int(units_raw)
    except (TypeError, ValueError):
        raise ValidationError('Units must be a whole number.', 'units')
    if not 1 <= units <= MAX_UNITS:
        raise ValidationError(f'Units must be between 1 and {MAX_UNITS}.', 'units')

    urgency = str(data.get('urgency') or '').strip().lower()
    if urgency not in URGENCY_LEVELS:
        raise ValidationError('Choose an urgency: normal, urgent or critical.', 'urgency')

    return {
        'blood_group': _blood_group(data, label='Blood group needed'),
        'units': units,
        'urgency': urgency,
        'needed_by': _date(data, 'needed_by', 'Needed by date'),
        'notes': _text(data, 'notes', 'Notes', max_len=500, required=False),
    }


def clean_availability(data):
    value = data.get('is_available')
    if not isinstance(value, bool):
        raise ValidationError('is_available must be true or false.', 'is_available')
    return value


def clean_response_status(value):
    if value not in ('accepted', 'rejected'):
        raise ValidationError('Status must be "accepted" or "rejected".', 'status')
    return value


def clean_request_status(value):
    if value not in ('fulfilled', 'cancelled'):
        raise ValidationError('Status must be "fulfilled" or "cancelled".', 'status')
    return value


def to_e164(raw, default_country='91'):
    """Normalise a phone number for SMS. Returns None if it cannot be made valid.

    Indian 10-digit numbers ("98765 43210") and "0"-prefixed forms get +91 added.
    """
    text = (raw or '').strip()
    if text.startswith('+'):
        digits = re.sub(r'\D', '', text)
        number = '+' + digits
    else:
        digits = re.sub(r'\D', '', text)
        if len(digits) == 10:
            number = f'+{default_country}{digits}'
        elif len(digits) == 11 and digits.startswith('0'):
            number = f'+{default_country}{digits[1:]}'
        elif len(digits) == 12 and digits.startswith(default_country):
            number = f'+{digits}'
        else:
            return None
    return number if 8 <= len(number) - 1 <= 15 else None
