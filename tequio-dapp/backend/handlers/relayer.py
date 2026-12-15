"""Programado cada minuto (EventBridge): procesa la outbox de anclajes en Base Sepolia."""
import json

from tequio import relayer


def handler(event=None, context=None):
    return {"statusCode": 200, "body": json.dumps(relayer.run_once())}
