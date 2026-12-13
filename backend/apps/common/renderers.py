from rest_framework.renderers import JSONRenderer


class EnvelopeJSONRenderer(JSONRenderer):
    """Render every success as {success, message, data, meta?}.

    Error responses are already enveloped by the exception handler and pass
    through untouched. Paginated payloads arrive as
    {"_pagination": {...}, "results": [...]}; the renderer lifts
    `_pagination` to `meta` and returns the list as `data`.
    """

    def render(self, data, accepted_media_type=None, renderer_context=None):
        response = (renderer_context or {}).get("response")

        if response is not None and response.status_code == 204:
            return b""

        if isinstance(data, dict) and "success" in data:
            return super().render(data, accepted_media_type, renderer_context)

        if isinstance(data, dict) and "_pagination" in data:
            payload = dict(data)
            meta = payload.pop("_pagination")
            data = payload.get("results", [])
        else:
            meta = None

        message = getattr(response, "envelope_message", None) or "OK"
        envelope = {"success": True, "message": message, "data": data}
        if meta is not None:
            envelope["meta"] = meta
        return super().render(envelope, accepted_media_type, renderer_context)
