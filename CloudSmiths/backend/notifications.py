"""Notifications: in-app inbox rows plus AWS SNS SMS alerts.

SMS is sent only when ``AWS_SNS_ENABLED=1`` (and AWS credentials are available to boto3).
Otherwise the message is logged, so local development never sends real texts.

Sending happens *after* the database transaction commits, so a failed SMS can never
roll back a request or an acceptance.
"""

import logging
import os

log = logging.getLogger('lifelink.notify')


def create_notification(conn, role, user_id, message, link=None):
    """Insert an in-app notification (caller owns the transaction)."""
    conn.execute(
        'INSERT INTO notifications (user_role, user_id, message, link) VALUES (?, ?, ?, ?)',
        (role, user_id, message, link),
    )


def sms_enabled():
    return os.environ.get('AWS_SNS_ENABLED') == '1'


def deliver_sms(messages):
    """Send ``[(e164_phone, text), ...]`` through SNS. Failures are logged, never raised."""
    if not messages:
        return
    if not sms_enabled():
        for phone, text in messages:
            log.info('SMS not sent (AWS_SNS_ENABLED is off) to %s: %s', phone, text)
        return

    try:
        import boto3  # imported lazily: only required when SNS is turned on
        client = boto3.client('sns', region_name=os.environ.get('AWS_REGION', 'ap-south-1'))
    except Exception:  # pragma: no cover - depends on the environment
        log.exception('Could not create the SNS client')
        return

    for phone, text in messages:
        try:
            client.publish(
                PhoneNumber=phone,
                Message=text,
                MessageAttributes={'AWS.SNS.SMS.SMSType': {'DataType': 'String', 'StringValue': 'Transactional'}},
            )
        except Exception:
            log.exception('SNS publish failed for %s', phone)


def map_link(latitude, longitude):
    return f'https://www.openstreetmap.org/?mlat={latitude:.6f}&mlon={longitude:.6f}#map=16/{latitude:.6f}/{longitude:.6f}'
