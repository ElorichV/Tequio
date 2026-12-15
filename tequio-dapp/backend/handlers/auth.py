"""POST /api/accounts, /api/auth/*, GET /api/me, GET /api/health, GET /api/public/stats."""
from tequio import accounts, auth, config
from tequio.http import ApiError, bearer_token, dispatch, json_body, query, response


def _create(event):
    if not config.allow_signup():
        raise ApiError(403, "SIGNUP_DISABLED")
    return response(201, accounts.create_account(json_body(event)))


def _login(event):
    return response(200, accounts.login(json_body(event)))


def _logout(event):
    token = bearer_token(event)
    auth.principal_from_token(token)
    auth.revoke_session(token)
    return response(204)


def _pair_start(event):
    return response(201, accounts.pair_start(auth.principal(event), json_body(event)))


def _pair_complete(event):
    return response(201, accounts.pair_complete(json_body(event)))


def _ws_ticket(event):
    p = auth.principal(event)
    p.require("ws")
    ticket, expires = auth.issue_ws_ticket(p)
    return response(201, {"ticket": ticket, "expiresAt": expires})


def _me(event):
    return response(200, accounts.me(auth.principal(event)))


def _health(event):
    return response(200, {"ok": True, "mode": config.pey_mode(), "chainId": 84532})


def _public_stats(event):
    return response(200, accounts.public_stats(query(event, "merchantId")), {"cache-control": "public, max-age=30"})


ROUTES = {
    "POST /api/accounts": _create,
    "POST /api/auth/login": _login,
    "POST /api/auth/logout": _logout,
    "POST /api/auth/pair/start": _pair_start,
    "POST /api/auth/pair/complete": _pair_complete,
    "POST /api/auth/ws-ticket": _ws_ticket,
    "GET /api/me": _me,
    "GET /api/health": _health,
    "GET /api/public/stats": _public_stats,
}


def handler(event, context=None):
    return dispatch(event, ROUTES)
