"""Programado cada 2 minutos: concilia ventas pendientes contra GET /transaction/codi/qr/{id} y vence las viejas."""
import json

from tequio import reconcile


def handler(event=None, context=None):
    return {"statusCode": 200, "body": json.dumps(reconcile.run_once())}
