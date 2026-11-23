from app.db.models import AuditEvent


def record(session, request_id, event_type, entity_type, entity_id, *, actor="user", **details):
    session.add(AuditEvent(
        request_id=request_id, event_type=event_type, entity_type=entity_type,
        entity_id=entity_id, actor=actor, details_json=details,
    ))
