"""GET/POST /api/channels y POST /api/channels/ingest/{channelId} (CloudEvents firmados)."""
from tequio import auth, channels
from tequio.http import dispatch, headers, json_body, path_param, raw_body, response

ROUTES = {
    "GET /api/channels": lambda e: response(200, channels.list_channels(auth.principal(e))),
    "POST /api/channels": lambda e: response(201, channels.create_channel(auth.principal(e), json_body(e))),
    "POST /api/channels/ingest/{channelId}": lambda e: response(
        200, channels.ingest(path_param(e, "channelId"), raw_body(e), headers(e))),
}


def handler(event, context=None):
    return dispatch(event, ROUTES)
