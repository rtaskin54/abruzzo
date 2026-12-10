import base64
import binascii
import hmac

from django.conf import settings
from django.http import HttpResponse


def _password_from(request):
    """Return the password from a Basic Authorization header, or None."""
    header = request.META.get("HTTP_AUTHORIZATION", "")
    scheme, _, encoded = header.partition(" ")
    if scheme.lower() != "basic" or not encoded:
        return None
    try:
        decoded = base64.b64decode(encoded.strip(), validate=True).decode("utf-8")
    except (binascii.Error, UnicodeDecodeError):
        return None
    _user, sep, password = decoded.partition(":")
    return password if sep else None


class NoindexMiddleware:
    """Mark every response noindex so the Demo never lands in search results.

    Sits first in MIDDLEWARE so it also covers 401s, redirects and static files.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response["X-Robots-Tag"] = "noindex"
        return response


class BasicAuthMiddleware:
    """Whole-site shared-password gate for the Demo.

    Any username is accepted; only the password is checked. Disabled when
    settings.BASIC_AUTH_PASSWORD is empty (local dev).
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        expected = settings.BASIC_AUTH_PASSWORD
        exempt = {"/robots.txt", settings.IYZICO_CALLBACK_PATH}
        if (
            expected
            and request.path not in exempt
            and not self._authorized(request, expected)
        ):
            response = HttpResponse("Yetkisiz erişim.", status=401)
            response["WWW-Authenticate"] = 'Basic realm="Abruzzo Demo", charset="UTF-8"'
            return response
        return self.get_response(request)

    @staticmethod
    def _authorized(request, expected):
        given = _password_from(request)
        return given is not None and hmac.compare_digest(
            given.encode("utf-8"), expected.encode("utf-8")
        )
