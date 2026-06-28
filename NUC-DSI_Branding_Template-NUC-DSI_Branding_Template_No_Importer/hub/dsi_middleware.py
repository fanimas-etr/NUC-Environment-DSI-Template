"""
DSI Wrapper Middleware
======================
Intercepts HTML responses from any mounted app and wraps them in the DSI
base template at request time.

Pages that originate from DSI-native templates are identified by the
<!-- DSI-BASE --> marker in base.html and are passed through untouched.

Skipped automatically:
  - Non-HTML responses (JSON, CSV, file downloads)
  - Streaming responses
  - Redirects (301/302/304)
  - Pages already containing the DSI marker
  - HTML fragments with no <html> tag (AJAX partials)

Head asset preservation:
  Stylesheet links, <style> blocks, and external <script src="..."> tags
  from the imported page's <head> are re-injected into the DSI shell so
  third-party CSS/JS libraries continue to load correctly.
"""

import re
from django.http import HttpResponse
from django.template.loader import render_to_string


DSI_MARKER = '<!-- DSI-BASE -->'


class DSIWrapperMiddleware:

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)

        if response.streaming:
            return response
        if response.status_code in (301, 302, 304):
            return response
        if 'text/html' not in response.get('Content-Type', ''):
            return response

        content = response.content.decode('utf-8', errors='replace')

        if DSI_MARKER in content:
            return response
        if '<html' not in content.lower():
            return response

        body       = _extract_body(content)
        extra_head = _extract_head_assets(content)

        wrapped = render_to_string(
            'base.html',
            {'injected_content': body, 'extra_head_injected': extra_head},
            request=request,
        )

        new_response = HttpResponse(wrapped, content_type='text/html; charset=utf-8')
        new_response.status_code = response.status_code
        return new_response


def _extract_body(html):
    m = re.search(r'<body[^>]*>(.*?)</body>', html, re.DOTALL | re.IGNORECASE)
    return m.group(1).strip() if m else html.strip()


def _extract_head_assets(html):
    head_m = re.search(r'<head[^>]*>(.*?)</head>', html, re.DOTALL | re.IGNORECASE)
    if not head_m:
        return ''
    head    = head_m.group(1)
    links   = re.findall(r'<link[^>]+rel=["\']stylesheet["\'][^>]*/?>',  head, re.IGNORECASE)
    styles  = re.findall(r'<style[^>]*>.*?</style>',                     head, re.DOTALL | re.IGNORECASE)
    scripts = re.findall(r'<script[^>]+src=[^>]+>[^<]*</script>',        head, re.DOTALL | re.IGNORECASE)
    return '\n'.join(links + styles + scripts)
